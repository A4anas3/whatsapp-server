"""
WhatsApp MCP Server — SQLite Credential & Config Store
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Stores bridge URL, GROQ API keys, webhook URL and other
config in a local SQLite DB (store/whatsapp_config.db).

Priority order used by whatsapp.py:
  1. SQLite config DB  ← this module
  2. .env / environment variables
  3. Hardcoded defaults
"""

import os
import sqlite3
from datetime import datetime, timezone
from typing import Optional

# ─── DB location: store/whatsapp_config.db (sibling of bridge/store/) ────────
_BASE = os.path.dirname(os.path.abspath(__file__))
_STORE_DIR = os.path.abspath(os.path.join(_BASE, "..", "..", "store"))
os.makedirs(_STORE_DIR, exist_ok=True)

DB_PATH = os.path.join(_STORE_DIR, "whatsapp_config.db")

# ─── Known config keys ────────────────────────────────────────────────────────
KEY_BRIDGE_URL  = "bridge_url"
KEY_API_BASE    = "api_base_url"
KEY_WEBHOOK_URL = "webhook_url"
KEY_GROQ_KEYS   = "groq_api_keys"   # stored as comma-separated list


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH, timeout=5)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    """Create the config table if it doesn't exist."""
    with _conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS whatsapp_config (
                key        TEXT PRIMARY KEY,
                value      TEXT,
                updated_at TEXT
            )
        """)
        c.commit()


# Initialise on import
try:
    init_db()
except Exception:
    pass


# ─── Core get / set ───────────────────────────────────────────────────────────

def get(key: str, default: Optional[str] = None) -> Optional[str]:
    """Return the stored value for key, or default if not set."""
    try:
        with _conn() as c:
            row = c.execute(
                "SELECT value FROM whatsapp_config WHERE key = ?", (key,)
            ).fetchone()
            if row and row["value"] is not None:
                return row["value"]
    except Exception:
        pass
    return default


def set(key: str, value: str):
    """Upsert a config value."""
    now = datetime.now(timezone.utc).isoformat()
    try:
        with _conn() as c:
            c.execute(
                """
                INSERT INTO whatsapp_config (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, str(value), now),
            )
            c.commit()
    except Exception as e:
        raise RuntimeError(f"config_store.set failed: {e}") from e


def delete(key: str):
    """Remove a config key."""
    try:
        with _conn() as c:
            c.execute("DELETE FROM whatsapp_config WHERE key = ?", (key,))
            c.commit()
    except Exception:
        pass


def all_config() -> dict:
    """Return all stored config as a plain dict."""
    try:
        with _conn() as c:
            rows = c.execute(
                "SELECT key, value, updated_at FROM whatsapp_config ORDER BY key"
            ).fetchall()
            return {r["key"]: {"value": r["value"], "updated_at": r["updated_at"]} for r in rows}
    except Exception:
        return {}


# ─── Convenience helpers ──────────────────────────────────────────────────────

def get_bridge_url(env_fallback: Optional[str] = None, default: str = "http://localhost:8080") -> str:
    """
    Return bridge URL with priority:
      SQLite → env var → default
    """
    stored = get(KEY_BRIDGE_URL)
    if stored:
        return stored.rstrip("/")
    if env_fallback:
        return env_fallback.rstrip("/")
    return default.rstrip("/")


def get_groq_keys() -> list:
    """Return list of GROQ API keys stored in SQLite (may be empty)."""
    raw = get(KEY_GROQ_KEYS, "")
    return [k.strip() for k in (raw or "").split(",") if k.strip()]


def set_groq_keys(keys: list):
    """Store a list of GROQ API keys."""
    set(KEY_GROQ_KEYS, ",".join(k.strip() for k in keys if k.strip()))


def get_webhook_url() -> Optional[str]:
    return get(KEY_WEBHOOK_URL)
