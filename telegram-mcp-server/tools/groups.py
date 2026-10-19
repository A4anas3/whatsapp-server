from typing import Optional, List, Dict, Any
from telethon.tl.functions.channels import (
    CreateChannelRequest,
    InviteToChannelRequest,
    ExportInviteRequest,
    EditAdminRequest
)
from telethon.tl.functions.messages import CreateChatRequest, AddChatUserRequest
from telethon.tl.types import ChatAdminRights
import telegram_client

async def create_group(title: str, users: List[str], account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    
    # Resolve user entities
    entities = []
    for u in users:
        try:
            ent = await telegram_client.resolve_entity(client, u)
            entities.append(ent)
        except Exception:
            pass

    # Create megagroup / supergroup
    res = await client(CreateChannelRequest(
        title=title,
        about="Created via Telegram MCP",
        megagroup=True
    ))
    channel = res.chats[0]
    
    # Invite users if provided
    if entities:
        try:
            await client(InviteToChannelRequest(channel=channel, users=entities))
        except Exception as e:
            pass

    # Generate invite link
    invite_link = None
    try:
        inv_res = await client(ExportInviteRequest(peer=channel))
        invite_link = inv_res.link
    except Exception:
        pass

    return {
        "success": True,
        "id": channel.id,
        "title": title,
        "invite_link": invite_link
    }

async def add_participants(chat_id: str, users: List[str], account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    user_entities = []
    for u in users:
        try:
            ue = await telegram_client.resolve_entity(client, u)
            user_entities.append(ue)
        except Exception:
            pass

    added_count = 0
    try:
        await client(InviteToChannelRequest(channel=entity, users=user_entities))
        added_count = len(user_entities)
    except Exception:
        # Fallback to AddChatUserRequest if basic group
        for ue in user_entities:
            try:
                await client(AddChatUserRequest(chat_id=entity.id, user_id=ue, fwd_limit=100))
                added_count += 1
            except Exception:
                pass

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "added_count": added_count
    }

async def get_invite_link(chat_id: str, account: str = "default") -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    inv = await client(ExportInviteRequest(peer=entity))
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "invite_link": inv.link
    }
