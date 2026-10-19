from datetime import datetime
from typing import Optional, List, Dict, Any
from telethon.tl.types import User, Channel, Chat
import telegram_client

async def send_message(
    target: str,
    text: str,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, target)

    kwargs: Dict[str, Any] = {}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)
    elif reply_to_msg_id:
        kwargs["reply_to"] = int(reply_to_msg_id)

    msg = await client.send_message(entity, text, **kwargs)
    return {
        "success": True,
        "message_id": msg.id,
        "chat_id": getattr(entity, "id", None),
        "date": msg.date.isoformat() if msg.date else None,
        "text": msg.text
    }

async def forward_messages(
    from_chat: str,
    message_ids: List[int],
    to_chat: str,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    from_entity = await telegram_client.resolve_entity(client, from_chat)
    to_entity = await telegram_client.resolve_entity(client, to_chat)

    forwarded = await client.forward_messages(to_entity, message_ids, from_entity)
    fwd_ids = [m.id for m in forwarded] if isinstance(forwarded, list) else [forwarded.id]
    return {
        "success": True,
        "forwarded_count": len(fwd_ids),
        "forwarded_ids": fwd_ids
    }

async def delete_messages(
    chat_id: str,
    message_ids: List[int],
    revoke: bool = True,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    await client.delete_messages(entity, message_ids, revoke=revoke)
    return {
        "success": True,
        "deleted_ids": message_ids,
        "revoked_for_everyone": revoke
    }

async def get_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    messages = []
    async for msg in client.iter_messages(entity, limit=limit, offset_id=offset_id):
        sender_id = msg.sender_id
        messages.append({
            "id": msg.id,
            "sender_id": sender_id,
            "text": msg.text or "",
            "date": msg.date.isoformat() if msg.date else None,
            "is_reply": bool(msg.reply_to),
            "reply_to_msg_id": msg.reply_to.reply_to_msg_id if msg.reply_to else None,
            "media_type": type(msg.media).__name__ if msg.media else None
        })

    return {
        "chat_id": getattr(entity, "id", None),
        "count": len(messages),
        "messages": messages
    }

async def search_messages(
    chat_id: str,
    query: str,
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    results = []
    async for msg in client.iter_messages(entity, search=query, limit=limit):
        results.append({
            "id": msg.id,
            "sender_id": msg.sender_id,
            "text": msg.text or "",
            "date": msg.date.isoformat() if msg.date else None,
            "media_type": type(msg.media).__name__ if msg.media else None
        })

    return {
        "query": query,
        "count": len(results),
        "messages": results
    }

async def mark_as_read(
    chat_id: str,
    max_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    await client.send_read_acknowledge(entity, max_id=max_id)
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "max_id": max_id
    }
