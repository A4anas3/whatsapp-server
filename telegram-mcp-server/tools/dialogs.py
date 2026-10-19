from typing import Optional, List, Dict, Any
from telethon.tl.types import User, Channel, Chat
import telegram_client

async def list_dialogs(limit: int = 30, account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    dialogs = []

    async for d in client.iter_dialogs(limit=limit):
        entity = d.entity
        chat_type = "user"
        if isinstance(entity, Channel):
            chat_type = "supergroup" if entity.megagroup else "channel"
        elif isinstance(entity, Chat):
            chat_type = "group"
        elif isinstance(entity, User):
            chat_type = "bot" if entity.bot else "user"

        dialogs.append({
            "id": d.id,
            "title": d.title or d.name or "",
            "type": chat_type,
            "unread_count": d.unread_count,
            "last_message": d.message.text if d.message else "",
            "last_message_date": d.date.isoformat() if d.date else None
        })

    return {
        "count": len(dialogs),
        "dialogs": dialogs
    }

async def get_chat_info(chat_id: str, account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    chat_type = "user"
    if isinstance(entity, Channel):
        chat_type = "supergroup" if entity.megagroup else "channel"
    elif isinstance(entity, Chat):
        chat_type = "group"
    elif isinstance(entity, User):
        chat_type = "bot" if entity.bot else "user"

    return {
        "id": getattr(entity, "id", None),
        "title": getattr(entity, "title", None) or getattr(entity, "first_name", ""),
        "username": getattr(entity, "username", None),
        "type": chat_type,
        "participants_count": getattr(entity, "participants_count", None),
        "verified": getattr(entity, "verified", False),
        "restricted": getattr(entity, "restricted", False)
    }
