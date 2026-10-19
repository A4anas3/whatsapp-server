import os
from typing import Optional, List, Dict, Any
from telethon.tl.functions.channels import (
    CreateChannelRequest,
    InviteToChannelRequest,
    EditAdminRequest,
    EditTitleRequest as EditChannelTitleRequest,
    EditPhotoRequest as EditChannelPhotoRequest,
    JoinChannelRequest
)
from telethon.tl.functions.messages import (
    CreateChatRequest,
    AddChatUserRequest,
    EditChatTitleRequest,
    EditChatAboutRequest,
    EditChatPhotoRequest,
    ImportChatInviteRequest,
    ExportChatInviteRequest,
)
from telethon.tl.types import (
    Channel,
    Chat,
    ChatAdminRights,
    ChatBannedRights,
    InputChatUploadedPhoto
)
import telegram_client


async def create_group(title: str, users: List[str], account: str = "default") -> Dict[str, Any]:
    """Create a new Telegram supergroup / community parent and invite initial users."""
    client = await telegram_client.get_client(account)
    
    entities = []
    for u in users:
        try:
            ent = await telegram_client.resolve_entity(client, u)
            entities.append(ent)
        except Exception:
            pass

    res = await client(CreateChannelRequest(
        title=title,
        about="Created via Telegram MCP",
        megagroup=True
    ))
    channel = res.chats[0]
    
    if entities:
        try:
            await client(InviteToChannelRequest(channel=channel, users=entities))
        except Exception:
            pass

    invite_link = None
    try:
        inv_res = await client(ExportChatInviteRequest(peer=channel))
        invite_link = inv_res.link
    except Exception:
        pass

    return {
        "success": True,
        "id": channel.id,
        "title": title,
        "invite_link": invite_link
    }


async def create_channel(title: str, about: str = "", is_megagroup: bool = False, account: str = "default") -> Dict[str, Any]:
    """Create a public or private Telegram broadcast Channel (or supergroup if is_megagroup=True)."""
    client = await telegram_client.get_client(account)
    res = await client(CreateChannelRequest(
        title=title,
        about=about or "",
        megagroup=is_megagroup
    ))
    channel = res.chats[0]
    
    invite_link = None
    try:
        inv_res = await client(ExportChatInviteRequest(peer=channel))
        invite_link = inv_res.link
    except Exception:
        pass

    return {
        "success": True,
        "id": channel.id,
        "title": title,
        "is_channel": not is_megagroup,
        "invite_link": invite_link
    }


async def join_channel(link_or_username: str, account: str = "default") -> Dict[str, Any]:
    """Join a public Telegram channel/group (@username) or a private invite link (t.me/+...)."""
    client = await telegram_client.get_client(account)
    clean = str(link_or_username).strip()

    if "t.me/+" in clean or "joinchat/" in clean:
        hash_code = clean.split("+")[-1].split("/")[-1].strip()
        updates = await client(ImportChatInviteRequest(hash_code))
        chat = updates.chats[0] if updates.chats else None
        return {
            "success": True,
            "joined": getattr(chat, "title", clean),
            "id": getattr(chat, "id", None)
        }
    else:
        entity = await telegram_client.resolve_entity(client, clean)
        await client(JoinChannelRequest(entity))
        return {
            "success": True,
            "joined": getattr(entity, "title", getattr(entity, "username", clean)),
            "id": getattr(entity, "id", None)
        }


async def add_participants(chat_id: str, users: List[str], account: str = "default") -> Dict[str, Any]:
    """Add contacts or users to an existing group or channel."""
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


async def manage_participants(
    chat_id: str,
    user: str,
    action: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Manage group members: 'kick' (remove), 'ban' (blacklist), 'promote' (make admin), or 'demote' (remove admin)."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    target_user = await telegram_client.resolve_entity(client, user)

    clean_action = action.lower().strip()
    if clean_action == "kick":
        await client.kick_participant(entity, target_user)
    elif clean_action == "ban":
        banned_rights = ChatBannedRights(until_date=None, view_messages=True, send_messages=True)
        await client.edit_permissions(entity, target_user, banned_rights)
    elif clean_action == "promote":
        admin_rights = ChatAdminRights(
            change_info=True,
            post_messages=True,
            edit_messages=True,
            delete_messages=True,
            ban_users=True,
            invite_users=True,
            pin_messages=True,
            manage_topics=True
        )
        await client.edit_admin(entity, target_user, admin_rights)
    elif clean_action == "demote":
        empty_rights = ChatAdminRights(
            change_info=False,
            post_messages=False,
            edit_messages=False,
            delete_messages=False,
            ban_users=False,
            invite_users=False,
            pin_messages=False
        )
        await client.edit_admin(entity, target_user, empty_rights)
    else:
        raise ValueError(f"Unknown action '{action}'. Supported: 'kick', 'ban', 'promote', 'demote'.")

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "user": user,
        "action": clean_action
    }


async def ban_and_clean_spammer(
    chat_id: str,
    spammer: str,
    message_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """1-Click Anti-Spam Moderation: Revokes/deletes offending spam message for everyone and kicks/bans the spammer."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    spammer_entity = await telegram_client.resolve_entity(client, spammer)

    # 1. Delete message for everyone if message_id provided
    deleted = False
    if message_id is not None:
        try:
            await client.delete_messages(entity, [int(message_id)], revoke=True)
            deleted = True
        except Exception:
            pass

    # 2. Kick/ban spammer
    await client.kick_participant(entity, spammer_entity)

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "spammer": spammer,
        "message_deleted": deleted,
        "status": "kicked_and_cleaned"
    }


async def get_invite_link(chat_id: str, account: str = "default") -> Dict[str, Any]:
    """Retrieve or export public invite link (https://t.me/...) for a chat or channel."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    inv = await client(ExportChatInviteRequest(peer=entity))
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "invite_link": inv.link
    }


async def set_chat_title(chat_id: str, title: str, account: str = "default") -> Dict[str, Any]:
    """Update or rename a Telegram group or channel's title."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    if isinstance(entity, Channel):
        await client(EditChannelTitleRequest(channel=entity, title=title))
    else:
        await client(EditChatTitleRequest(chat_id=entity.id, title=title))

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "new_title": title
    }


async def set_chat_topic(chat_id: str, topic: str, account: str = "default") -> Dict[str, Any]:
    """Change or update a Telegram group or channel's description / about section."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    await client(EditChatAboutRequest(peer=entity, about=topic))
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "new_topic": topic
    }


async def set_chat_photo(chat_id: str, photo_path: str, account: str = "default") -> Dict[str, Any]:
    """Update a group or channel's profile avatar/photo using a local image file."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    if not os.path.exists(photo_path):
        raise FileNotFoundError(f"Photo file not found: {photo_path}")

    uploaded_file = await client.upload_file(photo_path)
    if isinstance(entity, Channel):
        await client(EditChannelPhotoRequest(channel=entity, photo=uploaded_file))
    else:
        await client(EditChatPhotoRequest(chat_id=entity.id, photo=uploaded_file))

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "photo": os.path.basename(photo_path)
    }
