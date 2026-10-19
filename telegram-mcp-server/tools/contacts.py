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
