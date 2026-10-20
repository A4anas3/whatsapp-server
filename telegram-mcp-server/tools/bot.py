"""
Bot and account status helper tools for Telegram MCP Server.
"""
from typing import Optional, Dict, Any
import telegram_client

async def get_accounts_status(account: str = "default") -> Dict[str, Any]:
    """Inspect connection and authorization status of Telegram account."""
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
        }
    except Exception as e:
        return {
            "account": account,
            "connected": False,
            "authorized": False,
            "error": str(e),
        }

async def bot_send_post(chat_id: str, text: str, **kwargs) -> Dict[str, Any]:
    return {"success": False, "error": "Bot API not configured"}

async def bot_send_document(chat_id: str, file_path: str, **kwargs) -> Dict[str, Any]:
    return {"success": False, "error": "Bot API not configured"}

async def bot_pin_message(chat_id: str, message_id: int, **kwargs) -> Dict[str, Any]:
    return {"success": False, "error": "Bot API not configured"}
