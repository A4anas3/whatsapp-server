"""
Groq Whisper Speech-to-Text Engine with Round-Robin API Key Pool & RPM Rate Limiting.

Features:
- Multi-key rotation across configured Groq API keys (Round-Robin).
- Sliding-window Requests Per Minute (RPM) tracker (default safe limit: 18 RPM per key).
- Automatic failover: If a key hits HTTP 429, it enters a 60-second cooldown and the request immediately retries on the next healthy key.
- Supports Whisper Large v3 Turbo and Whisper Large v3 for ultra-fast, high-accuracy multilingual audio transcription.
"""
import os
import time
import asyncio
import logging
from collections import deque
from typing import List, Dict, Any, Optional
import httpx
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

logger = logging.getLogger("groq_transcriber")

DEFAULT_FALLBACK_KEYS = [
    "gsk_REDACTED",
    "gsk_REDACTED"
]

class GroqKeyEntry:
    def __init__(self, key: str, rpm_limit: int = 18):
        self.key = key.strip()
        self.rpm_limit = rpm_limit
        self.timestamps: deque = deque()
        self.cooldown_until: float = 0.0
        self.total_success: int = 0
        self.total_errors: int = 0

    def clean_timestamps(self, now: float):
        """Purge timestamps older than 60 seconds from the sliding window."""
        cutoff = now - 60.0
        while self.timestamps and self.timestamps[0] < cutoff:
            self.timestamps.popleft()

    def is_available(self, now: float) -> bool:
        if now < self.cooldown_until:
            return False
        self.clean_timestamps(now)
        return len(self.timestamps) < self.rpm_limit

    def mark_used(self, now: float):
        self.timestamps.append(now)
        self.total_success += 1

    def mark_rate_limited(self, cooldown_seconds: float = 60.0):
        self.cooldown_until = time.time() + cooldown_seconds
        self.total_errors += 1
        logger.warning(f"Groq Key {self.key[:8]}... entered cooldown for {cooldown_seconds}s due to 429 rate limit.")


class GroqKeyPool:
    def __init__(self):
        self._lock = asyncio.Lock()
        self.current_idx = 0
        self.entries: List[GroqKeyEntry] = []
        self._load_keys()

    def _load_keys(self):
        raw = os.environ.get("GROQ_API_KEYS", "")
        keys = [k.strip() for k in raw.split(",") if k.strip()]
        if not keys:
            keys = list(DEFAULT_FALLBACK_KEYS)

        rpm_limit = int(os.environ.get("GROQ_RPM_LIMIT", "18"))
        self.entries = [GroqKeyEntry(k, rpm_limit=rpm_limit) for k in keys]
        logger.info(f"Initialized GroqKeyPool with {len(self.entries)} keys (RPM limit per key: {rpm_limit})")

    async def get_next_key(self) -> GroqKeyEntry:
        async with self._lock:
            now = time.time()
            total = len(self.entries)
            if total == 0:
                self._load_keys()
                total = len(self.entries)
                if total == 0:
                    raise RuntimeError("No Groq API keys available in pool.")

            # Search starting from current_idx in round-robin fashion
            for i in range(total):
                idx = (self.current_idx + i) % total
                entry = self.entries[idx]
                if entry.is_available(now):
                    self.current_idx = (idx + 1) % total
                    entry.mark_used(now)
                    return entry

            # If all keys are at capacity, pick the one that frees up earliest
            earliest_time = float("inf")
            best_entry = self.entries[self.current_idx]
            for entry in self.entries:
                entry.clean_timestamps(now)
                earliest_for_entry = entry.cooldown_until
                if entry.timestamps:
                    earliest_for_entry = max(earliest_for_entry, entry.timestamps[0] + 60.0)
                if earliest_for_entry < earliest_time:
                    earliest_time = earliest_for_entry
                    best_entry = entry

            wait_duration = max(0.0, earliest_time - now)
            if wait_duration > 0 and wait_duration < 15.0:
                logger.info(f"All Groq keys at capacity. Waiting {wait_duration:.1f}s for next slot...")
                await asyncio.sleep(wait_duration)
                now = time.time()

            best_entry.mark_used(now)
            self.current_idx = (self.current_idx + 1) % total
            return best_entry

    def get_status(self) -> List[Dict[str, Any]]:
        now = time.time()
        status = []
        for i, e in enumerate(self.entries):
            e.clean_timestamps(now)
            status.append({
                "index": i + 1,
                "key_preview": f"{e.key[:8]}...{e.key[-4:]}",
                "rpm_current": len(e.timestamps),
                "rpm_limit": e.rpm_limit,
                "in_cooldown": now < e.cooldown_until,
                "cooldown_remaining_sec": max(0.0, round(e.cooldown_until - now, 1)),
                "total_transcriptions": e.total_success
            })
        return status


# Singleton instance
_pool = GroqKeyPool()


async def transcribe_audio_file(
    file_path: str,
    model: Optional[str] = None,
    prompt: Optional[str] = None,
    language: Optional[str] = None
) -> Dict[str, Any]:
    """
    Transcribe any audio file using Groq Whisper with automatic Round-Robin key rotation and rate limiting.
    """
    if not os.path.isfile(file_path):
        return {"success": False, "error": f"Audio file not found: {file_path}"}

    model_name = model or os.environ.get("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")
    attempts = len(_pool.entries)
    last_error = "Unknown error"

    for attempt in range(max(1, attempts)):
        entry = await _pool.get_next_key()
        try:
            with open(file_path, "rb") as f:
                file_bytes = f.read()

            filename = os.path.basename(file_path)
            files = {"file": (filename, file_bytes)}
            data = {"model": model_name}
            if prompt:
                data["prompt"] = prompt
            if language:
                data["language"] = language

            headers = {
                "Authorization": f"Bearer {entry.key}"
            }

            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    files=files,
                    data=data,
                    headers=headers
                )

                if resp.status_code == 200:
                    result = resp.json()
                    transcribed_text = result.get("text", "").strip()
                    return {
                        "success": True,
                        "text": transcribed_text,
                        "model": model_name,
                        "provider": "groq_whisper",
                        "key_used": f"{entry.key[:8]}...{entry.key[-4:]}",
                        "file_name": filename
                    }

                if resp.status_code == 429:
                    entry.mark_rate_limited(cooldown_seconds=60.0)
                    last_error = f"HTTP 429 Rate Limit on key {entry.key[:8]}... Retrying next key."
                    logger.warning(last_error)
                    continue

                last_error = f"Groq HTTP {resp.status_code} - {resp.text}"
                logger.error(f"Groq API error on attempt {attempt+1}: {last_error}")

        except Exception as e:
            last_error = str(e)
            logger.error(f"Error during Groq transcription attempt {attempt+1}: {e}")

    return {
        "success": False,
        "error": f"All Groq key attempts failed. Last error: {last_error}",
        "file_path": file_path
    }


def get_pool_status() -> List[Dict[str, Any]]:
    """Return health and RPM metrics for all Groq keys in the pool."""
    return _pool.get_status()
