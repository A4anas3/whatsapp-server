from typing import Optional, List, Dict, Any
from telethon.tl.functions.contacts import SearchRequest, GetContactsRequest
import telegram_client

async def search_contacts(query: str, limit: int = 20, account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    res = await client(SearchRequest(q=query, limit=limit))

    users = []
    for u in res.users:
        users.append({
            "id": u.id,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "username": u.username,
            "phone": u.phone,
            "is_bot": u.bot
        })

    return {
        "query": query,
        "count": len(users),
        "contacts": users
    }

async def get_me(account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    me = await client.get_me()
    return {
        "id": me.id,
        "first_name": me.first_name,
        "last_name": me.last_name,
        "username": me.username,
        "phone": me.phone,
        "is_premium": getattr(me, "premium", False)
    }


async def get_user_profile(user_id: str, account: str = "default") -> Dict[str, Any]:
    """Retrieve full user profile including bio/about, common chats count, username, and identity."""
    from telethon.tl.functions.users import GetFullUserRequest
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, user_id)
    try:
        full = await client(GetFullUserRequest(id=entity))
        user = full.users[0] if full.users else entity
        full_user = full.full_user
        return {
            "success": True,
            "id": getattr(user, "id", None),
            "first_name": getattr(user, "first_name", None),
            "last_name": getattr(user, "last_name", None),
            "username": getattr(user, "username", None),
            "phone": getattr(user, "phone", None),
            "about": getattr(full_user, "about", None),
            "common_chats_count": getattr(full_user, "common_chats_count", 0),
            "is_bot": getattr(user, "bot", False),
            "is_verified": getattr(user, "verified", False),
            "is_premium": getattr(user, "premium", False)
        }
    except Exception as e:
        return {
            "success": False,
            "id": getattr(entity, "id", None),
            "first_name": getattr(entity, "first_name", None),
            "username": getattr(entity, "username", None),
            "error": str(e)
        }

