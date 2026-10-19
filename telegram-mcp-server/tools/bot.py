import os
import io
import logging
from typing import Optional, Dict, Any
import httpx
import telegram_client
import config

logger = logging.getLogger("telegram_bot_tools")
TELEGRAM_API_BASE = "https://api.telegram.org"


def resolve_bot_token(provided_token: Optional[str] = None) -> str:
    """Resolves bot token from argument, environment, or settings."""
    token = (
        (provided_token or "").strip()
        or os.getenv("DEFENCE_BOT_TOKEN", "").strip()
        or os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        or getattr(config, "DEFENCE_BOT_TOKEN", "")
        or getattr(config, "TELEGRAM_BOT_TOKEN", "")
    )
    return str(token).strip()


async def bot_send_post(
    chat_id: str,
    text: str,
    parse_mode: str = "HTML",
    topic_id: Optional[int] = None,
    disable_preview: bool = False,
    bot_token: Optional[str] = None
) -> Dict[str, Any]:
    """
    Broadcast an official managed announcement post using the official Telegram Bot (@SSBCoreAI_Defence_bot).
    Bypasses user account limits and displays the official verified bot badge in public channels/supergroups.
    
    Args:
        chat_id: Target username (e.g. '@ssbchannel'), numeric chat ID, or user ID.
        text: Announcement text (supports HTML or Markdown).
        parse_mode: 'HTML' (default) or 'Markdown'.
        topic_id: Optional forum topic thread ID.
        disable_preview: Disable web link previews.
        bot_token: Optional bot token override.
    """
    token = resolve_bot_token(bot_token)
    if not token:
        raise ValueError("Telegram Bot Token is not configured. Set DEFENCE_BOT_TOKEN or pass bot_token.")

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": disable_preview
    }
    if topic_id is not None:
        payload["message_thread_id"] = int(topic_id)

    async with httpx.AsyncClient(timeout=20.0) as http_client:
        resp = await http_client.post(url, json=payload)
        data = resp.json()

    if not data.get("ok"):
        return {
            "success": False,
            "error": data.get("description", "Bot sendMessage failed"),
            "raw": data
        }

    res_data = data.get("result", {})
    return {
        "success": True,
        "message_id": res_data.get("message_id"),
        "sender": res_data.get("from", {}).get("username", "Official Bot"),
        "chat_id": res_data.get("chat", {}).get("id"),
        "date": res_data.get("date")
    }


async def bot_send_document(
    chat_id: str,
    document_path_or_url: str,
    filename: Optional[str] = None,
    caption: str = "",
    topic_id: Optional[int] = None,
    bot_token: Optional[str] = None
) -> Dict[str, Any]:
    """
    Broadcast an official PDF brief, study notes, or document directly via the official Bot.
    
    Args:
        chat_id: Target channel/group username or numeric ID.
        document_path_or_url: Local file path OR public http/https URL of the PDF/document.
        filename: Optional custom filename display (e.g. 'Daily_Current_Affairs.pdf').
        caption: Optional caption to display below the document.
        topic_id: Optional forum thread ID.
        bot_token: Optional bot token override.
    """
    token = resolve_bot_token(bot_token)
    if not token:
        raise ValueError("Telegram Bot Token is not configured. Set DEFENCE_BOT_TOKEN or pass bot_token.")

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendDocument"

    # Check if local file or URL
    clean_target = document_path_or_url.strip()
    data_payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "caption": caption,
        "parse_mode": "HTML"
    }
    if topic_id is not None:
        data_payload["message_thread_id"] = int(topic_id)

    async with httpx.AsyncClient(timeout=45.0) as http_client:
        if clean_target.startswith("http://") or clean_target.startswith("https://"):
            data_payload["document"] = clean_target
            resp = await http_client.post(url, data=data_payload)
        else:
            if not os.path.exists(clean_target):
                raise FileNotFoundError(f"Local document not found: {clean_target}")

            fname = filename or os.path.basename(clean_target)
            with open(clean_target, "rb") as f:
                file_bytes = f.read()

            files = {"document": (fname, file_bytes, "application/octet-stream")}
            resp = await http_client.post(url, data=data_payload, files=files)

        data = resp.json()

    if not data.get("ok"):
        return {
            "success": False,
            "error": data.get("description", "Bot sendDocument failed"),
            "raw": data
        }

    res_data = data.get("result", {})
    return {
        "success": True,
        "message_id": res_data.get("message_id"),
        "sender": res_data.get("from", {}).get("username", "Official Bot"),
        "chat_id": res_data.get("chat", {}).get("id")
    }


async def bot_pin_message(
    chat_id: str,
    message_id: int,
    notify: bool = True,
    bot_token: Optional[str] = None
) -> Dict[str, Any]:
    """Pin an official announcement message in a Telegram group/channel via the official Bot."""
    token = resolve_bot_token(bot_token)
    if not token:
        raise ValueError("Telegram Bot Token is not configured. Set DEFENCE_BOT_TOKEN or pass bot_token.")

    url = f"{TELEGRAM_API_BASE}/bot{token}/pinChatMessage"
    payload = {
        "chat_id": chat_id,
        "message_id": int(message_id),
        "disable_notification": not notify
    }

    async with httpx.AsyncClient(timeout=15.0) as http_client:
        resp = await http_client.post(url, json=payload)
        data = resp.json()

    return {
        "success": bool(data.get("ok")),
        "chat_id": chat_id,
        "pinned_message_id": message_id,
        "error": data.get("description") if not data.get("ok") else None
    }


async def get_accounts_status(account: str = "default") -> Dict[str, Any]:
    """Check live connection and authorization status of user accounts and official Bot."""
    client = await telegram_client.get_client(account)
    is_connected = client.is_connected()
    is_authorized = await client.is_user_authorized() if is_connected else False

    user_info = None
    if is_authorized:
        try:
            me = await client.get_me()
            user_info = {
                "id": me.id,
                "first_name": me.first_name,
                "username": me.username,
                "phone": me.phone
            }
        except Exception:
            pass

    # Check bot status if token configured
    bot_token = resolve_bot_token()
    bot_info = None
    if bot_token:
        try:
            async with httpx.AsyncClient(timeout=10.0) as hc:
                r = await hc.get(f"{TELEGRAM_API_BASE}/bot{bot_token}/getMe")
                bdata = r.json()
                if bdata.get("ok"):
                    bot_info = bdata.get("result")
        except Exception:
            pass

    return {
        "success": True,
        "account": account,
        "user_client": {
            "connected": is_connected,
            "authorized": is_authorized,
            "profile": user_info
        },
        "official_bot": {
            "configured": bool(bot_token),
            "profile": bot_info
        }
    }
