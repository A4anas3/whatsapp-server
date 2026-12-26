from typing import Optional, List, Dict, Any
from telethon.tl.types import User, Channel, Chat
from telethon.tl.functions.messages import GetForumTopicsRequest
import telegram_client


async def list_dialogs(
    limit: int = 50,
    dialog_type: Optional[str] = None,
    query: Optional[str] = None,
    unread_only: bool = False,
    expand_topics: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """List Telegram conversations with rich filtering by type, title keyword, unread status, and forum topics."""
    client = await telegram_client.get_client(account)
    dialogs = []

    clean_query = query.strip().lower() if query else None
    clean_type = dialog_type.strip().lower() if dialog_type else None

    # Fetch extra dialogs to allow filtering down to requested limit
    fetch_limit = min(limit * 3 if (clean_query or clean_type or unread_only) else limit, 300)

    async for d in client.iter_dialogs(limit=fetch_limit, ignore_migrated=True):
        entity = d.entity
        is_direct = bool(d.is_user)
        is_channel = bool(d.is_channel)
        is_group = bool(d.is_group)
        is_forum = bool(getattr(entity, "forum", False))

        chat_type = "user"
        if isinstance(entity, Channel):
            chat_type = "supergroup" if entity.megagroup else "channel"
        elif isinstance(entity, Chat):
            chat_type = "group"
        elif isinstance(entity, User):
            chat_type = "bot" if entity.bot else "direct_chat"

        title = d.title or d.name or ""

        # 1. Title keyword search filter
        if clean_query and clean_query not in title.lower():
            continue

        # 2. Dialog type filter
        if clean_type:
            if clean_type in ("group", "groups") and not is_group:
                continue
            if clean_type in ("channel", "channels") and not (is_channel and not getattr(entity, "megagroup", False)):
                continue
            if clean_type in ("direct", "dm", "user", "users") and not is_direct:
                continue
            if clean_type in ("forum", "forums") and not is_forum:
                continue
            if clean_type == "bot" and chat_type != "bot":
                continue

        # 3. Unread count filter
        if unread_only and d.unread_count <= 0:
            continue

        item = {
            "id": d.id,
            "title": title,
            "username": getattr(entity, "username", None),
            "type": chat_type,
            "is_direct_chat": is_direct,
            "is_channel": is_channel,
            "is_group": is_group,
            "is_forum": is_forum,
            "unread_count": d.unread_count,
            "last_message": d.message.text if d.message else "",
            "last_message_date": d.date.isoformat() if d.date else None
        }
        dialogs.append(item)

        # 4. Expand forum community topics if requested
        if is_forum and expand_topics:
            try:
                input_peer = await client.get_input_entity(entity)
                topics_res = await client(GetForumTopicsRequest(
                    peer=input_peer,
                    offset_date=None,
                    offset_id=0,
                    offset_topic=0,
                    limit=50,
                    q=""
                ))
                for topic in getattr(topics_res, "topics", []):
                    t_id = getattr(topic, "id", None)
                    t_title = getattr(topic, "title", None)
                    if t_id and t_title:
                        dialogs.append({
                            "id": f"{d.id}/{t_id}",
                            "title": f"💬 {title} › {t_title}",
                            "username": getattr(entity, "username", None),
                            "type": "forum_topic",
                            "is_direct_chat": False,
                            "is_channel": False,
                            "is_group": True,
                            "is_forum_topic": True,
                            "parent_id": d.id,
                            "topic_id": t_id,
                            "unread_count": 0,
                            "last_message": "",
                            "last_message_date": None
                        })
            except Exception:
                pass

        if len(dialogs) >= limit:
            break

    return {
        "count": len(dialogs),
        "filter": {
            "dialog_type": clean_type,
            "query": clean_query,
            "unread_only": unread_only,
            "expand_topics": expand_topics
        },
        "dialogs": dialogs[:limit]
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
