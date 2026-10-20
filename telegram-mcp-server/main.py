import asyncio
import os
from typing import Optional, List, Dict, Any
try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("telegram")
except (ImportError, ModuleNotFoundError):
    from mcp.server.mcpserver import MCPServer
    mcp = MCPServer("telegram")

from tools.messaging import (
    send_message as _send_msg,
    edit_message as _edit_msg,
    forward_messages as _forward_msg,
    delete_messages as _delete_msg,
    get_history as _get_hist,
    search_messages as _search_msg,
    mark_as_read as _mark_read,
    react_to_message as _react_msg,
    set_typing as _set_typing,
    pin_message as _pin_msg,
    unpin_message as _unpin_msg,
    send_file as _send_file,
    download_media as _download_media,
    create_poll as _create_poll,
    transcribe_voice as _transcribe_voice,
    get_transcriber_pool_status as _get_transcriber_pool_status,
)
from tools.dialogs import (
    list_dialogs as _list_dialogs,
    get_chat_info as _get_chat_info,
)
from tools.groups import (
    create_group as _create_group,
    create_channel as _create_channel,
    join_channel as _join_channel,
    add_participants as _add_participants,
    manage_participants as _manage_participants,
    ban_and_clean_spammer as _ban_spammer,
    get_invite_link as _get_invite_link,
    set_chat_title as _set_chat_title,
    set_chat_topic as _set_chat_topic,
    set_chat_photo as _set_chat_photo,
    create_forum_topic as _create_forum_topic,
    edit_forum_topic as _edit_forum_topic,
    get_forum_topics as _get_forum_topics,
    leave_chat as _leave_chat,
    mute_chat as _mute_chat,
    unmute_chat as _unmute_chat,
)
from tools.contacts import (
    search_contacts as _search_contacts,
    get_me as _get_me,
    get_user_profile as _get_user_profile,
    block_user as _block_user,
    unblock_user as _unblock_user,
)
from tools.bot import (
    bot_send_post as _bot_send_post,
    bot_send_document as _bot_send_document,
    bot_pin_message as _bot_pin_msg,
    get_accounts_status as _get_accounts_status,
)


# =========================================================================
# 1. MESSAGING & MEDIA DISPATCH
# =========================================================================

@mcp.tool()
async def telegram_send_message(
    target: Optional[str] = None,
    recipient: Optional[str] = None,
    text: str = "",
    message: Optional[str] = None,
    file_path: Optional[str] = None,
    media_path: Optional[str] = None,
    media_url: Optional[str] = None,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    typing_delay: Optional[float] = None,
    buttons: Optional[List[Dict[str, str]]] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Send a message to a Telegram @username, phone number, chat ID, supergroup channel, or forum topic.
    - target / recipient: Channel username (e.g. '@my_channel'), channel/group ID (-100...), phone number, or user DM.
    - text / message: Text content or media caption (HTML formatted).
    - file_path / media_path / media_url: Path to file (photo, video, PDF, audio) with text as caption.
    - If buttons are provided or account='bot', broadcasts official interactive post via Bot API.
    - Simulates typing presence automatically if typing_delay > 0.
    """
    dest = target or recipient
    if not dest:
        return {"success": False, "error": "target or recipient required"}

    body = text if text else (message or "")
    media_file = file_path or media_path or media_url

    if buttons or account == "bot":
        if media_file:
            return await _bot_send_document(dest, media_file, caption=body, topic_id=topic_id)
        return await _bot_send_post(dest, body, buttons=buttons)

    if media_file:
        return await _send_file(dest, media_file, caption=body, topic_id=topic_id, account=account)
    return await _send_msg(dest, body, reply_to_msg_id, topic_id, typing_delay, account)


# =========================================================================
# 2. MESSAGE MODIFICATIONS & MEDIA ACTIONS
# =========================================================================

@mcp.tool()
async def telegram_message_action(
    chat_id: str,
    action: str,
    message_id: Optional[int] = None,
    message_ids: Optional[List[int]] = None,
    text: Optional[str] = None,
    reaction: str = "👍",
    to_chat: Optional[str] = None,
    notify: bool = True,
    unpin_all: bool = False,
    max_id: Optional[int] = None,
    revoke: bool = True,
    output_dir: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Perform action on existing Telegram messages:
    action:
    - 'edit': Edit text of a previously sent message (requires message_id, text)
    - 'delete': Delete/revoke messages for everyone (requires message_id or message_ids)
    - 'react': Add/clear emoji reaction (e.g. '👍', '🔥', '❤️', or '' to clear)
    - 'pin': Pin message in group/channel (requires message_id)
    - 'unpin': Unpin message (set unpin_all=True to clear all pins)
    - 'forward': Forward message(s) to to_chat (requires message_id or message_ids, to_chat)
    - 'mark_read': Mark chat messages as read up to max_id
    - 'download': Download media attachment (photo, video, voice note, PDF) to local disk (requires message_id)
    """
    if action == "edit":
        if message_id is None or text is None:
            return {"success": False, "error": "message_id and text required for edit"}
        return await _edit_msg(chat_id, message_id, text, account)
    elif action == "delete":
        mids = message_ids or ([message_id] if message_id is not None else [])
        if not mids:
            return {"success": False, "error": "message_id or message_ids required for delete"}
        return await _delete_msg(chat_id, mids, revoke, account)
    elif action == "react":
        if message_id is None:
            return {"success": False, "error": "message_id required for react"}
        return await _react_msg(chat_id, message_id, reaction, account)
    elif action == "pin":
        if message_id is None:
            return {"success": False, "error": "message_id required for pin"}
        return await _pin_msg(chat_id, message_id, notify, account)
    elif action == "unpin":
        mid = None if unpin_all else message_id
        return await _unpin_msg(chat_id, mid, account)
    elif action == "forward":
        mids = message_ids or ([message_id] if message_id is not None else [])
        if not mids or not to_chat:
            return {"success": False, "error": "message_ids and to_chat required for forward"}
        return await _forward_msg(chat_id, mids, to_chat, account)
    elif action == "mark_read":
        return await _mark_read(chat_id, max_id, account)
    elif action == "download":
        if message_id is None:
            return {"success": False, "error": "message_id required for download"}
        return await _download_media(chat_id, message_id, output_dir, account)
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


# =========================================================================
# 3. VOICE-TO-TEXT SPEECH RECOGNITION (GROQ WHISPER POOL)
# =========================================================================

@mcp.tool()
async def telegram_transcribe_voice(
    chat_id: str,
    message_id: int,
    account: str = "default"
) -> Dict[str, Any]:
    """Transcribe a voice note or video message into text using Groq Whisper (Whisper Large v3 Turbo with multi-key round-robin rotation and RPM tracking).
    - Works on free accounts (does NOT require Telegram Premium).
    - Guaranteed fallback: Downloads audio file locally and returns audio_file path even if API limits are reached.
    """
    return await _transcribe_voice(chat_id, message_id, account)


# =========================================================================
# 4. CONVERSATIONS & CHAT HISTORY
# =========================================================================

@mcp.tool()
async def telegram_list_dialogs(
    limit: int = 30,
    filter_type: str = "all",
    search_query: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """List recent conversations with unread counts and last message snippets.
    filter_type: 'all', 'groups', 'channels', 'users', or 'forums'.
    """
    return await _list_dialogs(limit=limit, dialog_type=filter_type, query=search_query, account=account)


@mcp.tool()
async def telegram_get_history(
    chat_id: str,
    query: Optional[str] = None,
    limit: int = 20,
    offset_id: int = 0,
    use_cache_only: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """Fetch or search historical messages from a chat with backward pagination and media metadata.
    - If query is provided, searches messages matching keyword.
    - If use_cache_only=True, retrieves immediately from local SQLite database (instant response, zero rate-limits).
    - Otherwise returns chronological message history up to offset_id from Telegram cloud and auto-caches into SQLite.
    """
    if query:
        return await _search_msg(chat_id, query, limit, use_cache_only=use_cache_only, account=account)
    return await _get_hist(chat_id, limit, offset_id, use_cache_only=use_cache_only, account=account)


# =========================================================================
# 5. GROUPS, CHANNELS, FORUMS & POLLS MANAGEMENT
# =========================================================================

@mcp.tool()
async def telegram_manage_chat(
    action: str = "get_info",
    chat_id: Optional[str] = None,
    title: Optional[str] = None,
    topic: Optional[str] = None,
    about: Optional[str] = None,
    photo_path: Optional[str] = None,
    is_channel: bool = False,
    user_id: Optional[str] = None,
    users: Optional[List[str]] = None,
    topic_id: Optional[int] = None,
    poll_question: Optional[str] = None,
    poll_options: Optional[List[str]] = None,
    is_quiz: bool = False,
    correct_option_id: Optional[int] = None,
    closed: Optional[bool] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Unified group, channel, supergroup forum, and poll administration tool.
    action:
    - 'get_info': Inspect chat metadata, participant count, and permissions (requires chat_id)
    - 'create': Create a new group or broadcast channel (requires title, users, is_channel)
    - 'update': Update chat title, topic/description, or avatar photo (requires chat_id)
    - 'get_invite_link': Retrieve/export public invite link (requires chat_id)
    - 'join': Join public or private group/channel by chat_id or username
    - 'leave': Leave a group or channel (requires chat_id)
    - 'add_users': Add members to group (requires chat_id, users)
    - 'kick' / 'ban' / 'unban' / 'promote' / 'demote': Member moderation (requires chat_id, user_id)
    - 'ban_spammer': 1-click ban spammer and wipe their recent messages (requires chat_id, user_id)
    - 'create_topic' / 'edit_topic' / 'list_topics': Manage supergroup forum topic threads
    - 'create_poll': Create native interactive poll or quiz (requires chat_id, poll_question, poll_options)
    """
    if action == "create":
        if not title:
            return {"success": False, "error": "title required to create group/channel"}
        if is_channel:
            return await _create_channel(title, about or "", account=account)
        return await _create_group(title, users or [], account=account)
    elif action == "update":
        if not chat_id:
            return {"success": False, "error": "chat_id required to update chat"}
        results = {}
        if title:
            results["title"] = await _set_chat_title(chat_id, title, account)
        if topic or about:
            results["topic"] = await _set_chat_topic(chat_id, topic or about, account)
        if photo_path:
            results["photo"] = await _set_chat_photo(chat_id, photo_path, account)
        return {"success": True, "chat_id": chat_id, "updated": results}
    elif action == "get_info":
        if not chat_id:
            return {"success": False, "error": "chat_id required"}
        return await _get_chat_info(chat_id, account)
    elif action == "get_invite_link":
        if not chat_id:
            return {"success": False, "error": "chat_id required"}
        return await _get_invite_link(chat_id, account)
    elif action == "join":
        target = chat_id or title
        if not target:
            return {"success": False, "error": "chat_id or channel username required to join"}
        return await _join_channel(target, account)
    elif action == "leave":
        if not chat_id:
            return {"success": False, "error": "chat_id required"}
        return await _leave_chat(chat_id, account)
    elif action == "add_users":
        if not chat_id:
            return {"success": False, "error": "chat_id required"}
        return await _add_participants(chat_id, users or ([user_id] if user_id else []), account)
    elif action == "ban_spammer":
        if not chat_id or not user_id:
            return {"success": False, "error": "chat_id and user_id required for ban_spammer"}
        return await _ban_spammer(chat_id, user_id, delete_all_messages=True, account=account)
    elif action in ["kick", "ban", "unban", "promote", "demote"]:
        if not chat_id or not user_id:
            return {"success": False, "error": f"chat_id and user_id required for {action}"}
        return await _manage_participants(chat_id, user_id, action, account)
    elif action == "create_topic":
        if not chat_id or not title:
            return {"success": False, "error": "chat_id and title required to create forum topic"}
        return await _create_forum_topic(chat_id, title, account=account)
    elif action == "edit_topic":
        if not chat_id or topic_id is None:
            return {"success": False, "error": "chat_id and topic_id required to edit forum topic"}
        return await _edit_forum_topic(chat_id, topic_id, title or "", closed=closed, account=account)
    elif action == "list_topics":
        if not chat_id:
            return {"success": False, "error": "chat_id required to list forum topics"}
        return await _get_forum_topics(chat_id, query=title, account=account)
    elif action == "create_poll":
        if not chat_id or not poll_question or not poll_options:
            return {"success": False, "error": "chat_id, poll_question, and poll_options required for create_poll"}
        return await _create_poll(chat_id, poll_question, poll_options, is_quiz=is_quiz, correct_option_id=correct_option_id, account=account)
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


# =========================================================================
# 6. USER PROFILE, CONTACTS & MODERATION
# =========================================================================

@mcp.tool()
async def telegram_user_settings(
    user_id: Optional[str] = None,
    action: str = "get_profile",
    query: Optional[str] = None,
    mute_minutes: Optional[int] = None,
    mute_forever: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """User profile inspection, contact search, privacy blocking, and chat notification muting.
    action: 'get_profile' (profile with bio), 'get_me' (logged-in account), 'search_contacts' (by name/username), 'block', 'unblock', 'mute', 'unmute'
    """
    if action == "get_me":
        return await _get_me(account)
    elif action == "search_contacts":
        return await _search_contacts(query or user_id or "", limit=20, account=account)
    elif action == "block":
        if not user_id:
            return {"success": False, "error": "user_id required for block"}
        return await _block_user(user_id, account)
    elif action == "unblock":
        if not user_id:
            return {"success": False, "error": "user_id required for unblock"}
        return await _unblock_user(user_id, account)
    elif action == "mute":
        target = user_id or query
        if not target:
            return {"success": False, "error": "chat/user ID required to mute"}
        return await _mute_chat(target, mute_minutes, mute_forever, account)
    elif action == "unmute":
        target = user_id or query
        if not target:
            return {"success": False, "error": "chat/user ID required to unmute"}
        return await _unmute_chat(target, account)
    else:
        target = user_id or query
        if not target:
            return await _get_me(account)
        return await _get_user_profile(target, account)


# =========================================================================
# 7. SYSTEM STATUS & CONNECTION HEALTH
# =========================================================================

@mcp.tool()
async def telegram_get_status(account: str = "default") -> Dict[str, Any]:
    """Inspect connection health for Telegram user accounts, official Bot API, and Groq Whisper transcriber pool."""
    accounts = await _get_accounts_status(account)
    pool = await _get_transcriber_pool_status()
    return {
        "success": True,
        "accounts": accounts,
        "speech_to_text_pool": pool
    }


@mcp.tool()
async def telegram_cleanup_messages(days: Optional[int] = 30) -> Dict[str, Any]:
    """Purge locally saved Telegram messages older than specified days (default: 30 days / 1 month).
    - days: Retention period in days (default 30). Messages older than this are permanently deleted to free disk space.
    """
    from message_store import cleanup_old_messages
    retention = days if days is not None else 30
    deleted = cleanup_old_messages(days=retention)
    return {
        "success": True,
        "deleted_count": deleted,
        "retention_days": retention,
        "message": f"Successfully deleted {deleted} local messages older than {retention} days."
    }


if __name__ == "__main__":
    mcp.run()
