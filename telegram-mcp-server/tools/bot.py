"""
Bot and account status helper tools for Telegram MCP Server.
Provides:
1. Connection health checks for Telegram MTProto accounts and Bot API.
2. Official Bot API broadcasting (interactive HTML, inline buttons, documents, pins) via Telegram Bot Token.
3. Autonomous Bot Interaction (querying and driving ANY external Telegram bot via MTProto userbot).
"""
import os
import io
import asyncio
import logging
from typing import Optional, List, Dict, Any, Union
import httpx

import config
import telegram_client

logger = logging.getLogger("telegram_bot_tools")
TELEGRAM_API_BASE = "https://api.telegram.org"


def _get_bot_token() -> str:
    """Retrieves configured Telegram Bot Token from config or environment."""
    return (getattr(config, "TELEGRAM_BOT_TOKEN", None) or os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("DEFENCE_BOT_TOKEN") or "").strip()


async def get_accounts_status(account: str = "default") -> Dict[str, Any]:
    """Inspect connection and authorization status of Telegram account and Bot API."""
    bot_token = _get_bot_token()
    bot_info = None
    if bot_token:
        try:
            async with httpx.AsyncClient(timeout=10.0) as http_client:
                r = await http_client.get(f"{TELEGRAM_API_BASE}/bot{bot_token}/getMe")
                if r.status_code == 200:
                    bot_data = r.json()
                    if bot_data.get("ok"):
                        bot_info = bot_data.get("result")
        except Exception as be:
            bot_info = {"error": str(be)}

    try:
        client = await telegram_client.get_client(account)
        is_conn = client.is_connected()
        is_auth = await client.is_user_authorized()
        me = await client.get_me() if is_auth else None
        return {
            "account": account,
            "connected": is_conn,
            "authorized": is_auth,
            "user": {
                "id": me.id if me else None,
                "first_name": me.first_name if me else None,
                "username": me.username if me else None,
                "phone": me.phone if me else None,
            } if me else None,
            "bot_api": {
                "configured": bool(bot_token),
                "bot_info": bot_info
            }
        }
    except Exception as e:
        return {
            "account": account,
            "connected": False,
            "authorized": False,
            "error": str(e),
            "bot_api": {
                "configured": bool(bot_token),
                "bot_info": bot_info
            }
        }


async def bot_get_me() -> Dict[str, Any]:
    """Fetch official bot profile and verification using Telegram Bot API."""
    token = _get_bot_token()
    if not token:
        return {"success": False, "error": "TELEGRAM_BOT_TOKEN is not configured"}
    url = f"{TELEGRAM_API_BASE}/bot{token}/getMe"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            return resp.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


async def bot_send_post(
    chat_id: str,
    text: str,
    buttons: Optional[List[Dict[str, str]]] = None,
    parse_mode: str = "HTML",
    topic_id: Optional[int] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Broadcast an official interactive HTML post with optional inline URL buttons via Telegram Bot API.
    buttons: List of dicts with 'text' and 'url' (e.g. [{"text": "Register", "url": "https://..."}]).
    """
    token = _get_bot_token()
    if not token:
        return {"success": False, "error": "TELEGRAM_BOT_TOKEN is not configured"}

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
    payload: Dict[str, Any] = {
        "chat_id": str(chat_id).strip(),
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": kwargs.get("disable_web_page_preview", False)
    }
    if topic_id is not None:
        payload["message_thread_id"] = int(topic_id)

    if buttons and isinstance(buttons, list):
        inline_keyboard = []
        row = []
        for btn in buttons:
            if isinstance(btn, dict) and "text" in btn and "url" in btn:
                row.append({"text": btn["text"], "url": btn["url"]})
                if len(row) >= 2:
                    inline_keyboard.append(row)
                    row = []
        if row:
            inline_keyboard.append(row)
        if inline_keyboard:
            payload["reply_markup"] = {"inline_keyboard": inline_keyboard}

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, json=payload)
            data = resp.json()
            return {"success": bool(data.get("ok")), "response": data}
    except Exception as e:
        return {"success": False, "error": str(e)}


async def bot_send_document(
    chat_id: str,
    file_path: str,
    caption: Optional[str] = None,
    topic_id: Optional[int] = None,
    **kwargs
) -> Dict[str, Any]:
    """Broadcast a PDF, document, or media file to a channel/group via Telegram Bot API."""
    token = _get_bot_token()
    if not token:
        return {"success": False, "error": "TELEGRAM_BOT_TOKEN is not configured"}

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendDocument"
    data: Dict[str, Any] = {
        "chat_id": str(chat_id).strip(),
    }
    if caption:
        data["caption"] = caption
        data["parse_mode"] = "HTML"
    if topic_id is not None:
        data["message_thread_id"] = int(topic_id)

    if not os.path.exists(file_path):
        return {"success": False, "error": f"File does not exist: {file_path}"}

    try:
        fname = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            file_bytes = f.read()

        files = {"document": (fname, file_bytes, "application/octet-stream")}
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, data=data, files=files)
            res_json = resp.json()
            return {"success": bool(res_json.get("ok")), "response": res_json}
    except Exception as e:
        return {"success": False, "error": str(e)}


async def bot_pin_message(
    chat_id: str,
    message_id: int,
    disable_notification: bool = False,
    **kwargs
) -> Dict[str, Any]:
    """Pin a message in a channel or group via Telegram Bot API."""
    token = _get_bot_token()
    if not token:
        return {"success": False, "error": "TELEGRAM_BOT_TOKEN is not configured"}

    url = f"{TELEGRAM_API_BASE}/bot{token}/pinChatMessage"
    payload = {
        "chat_id": str(chat_id).strip(),
        "message_id": int(message_id),
        "disable_notification": disable_notification
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            data = resp.json()
            return {"success": bool(data.get("ok")), "response": data}
    except Exception as e:
        return {"success": False, "error": str(e)}


async def interact_with_bot(
    bot_username: str,
    command: str,
    args: Optional[str] = None,
    wait_for_reply: bool = True,
    timeout_seconds: float = 8.0,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Autonomously interacts with ANY Telegram bot (e.g. @BotFather, @pehlakadam_bot, quiz bots)
    using the MTProto user account. Sends commands (/start, /help, etc.), queries, or messages,
    and captures the bot's direct reply text and inline buttons.
    """
    client = await telegram_client.get_client(account)
    clean_target = str(bot_username).strip()
    entity = await telegram_client.resolve_entity(client, clean_target)

    cmd_text = command.strip()
    if not cmd_text.startswith("/") and not cmd_text.startswith("!"):
        cmd_text = f"/{cmd_text}"
    if args:
        cmd_text = f"{cmd_text} {args.strip()}"

    sent_msg = await client.send_message(entity, cmd_text)

    if not wait_for_reply:
        return {
            "success": True,
            "bot": clean_target,
            "command_sent": cmd_text,
            "sent_message_id": sent_msg.id,
            "reply": None
        }

    # Poll for bot reply with timeout
    poll_interval = 0.5
    iterations = int(timeout_seconds / poll_interval)
    bot_reply = None

    for _ in range(iterations):
        await asyncio.sleep(poll_interval)
        async for msg in client.iter_messages(entity, limit=5):
            if not msg.out and msg.id > sent_msg.id:
                # Capture reply
                buttons = []
                if msg.buttons:
                    for row in msg.buttons:
                        for b in row:
                            buttons.append({
                                "text": b.text,
                                "data": b.data.decode("utf-8", errors="ignore") if getattr(b, "data", None) else None,
                                "url": getattr(b, "url", None)
                            })
                bot_reply = {
                    "id": msg.id,
                    "text": msg.text or "",
                    "date": msg.date.isoformat() if msg.date else None,
                    "buttons": buttons if buttons else None
                }
                break
        if bot_reply:
            break

    return {
        "success": True,
        "bot": clean_target,
        "command_sent": cmd_text,
        "sent_message_id": sent_msg.id,
        "reply_received": bool(bot_reply),
        "reply": bot_reply
    }
