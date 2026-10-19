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
# 1. MESSAGING TOOLS (Unified text + media)
# =========================================================================

@mcp.tool()
async def telegram_send_message(
    target: str,
    text: str = "",
    file_path: Optional[str] = None,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    typing_delay: Optional[float] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Send a message to a Telegram @username, phone number, chat ID, or forum topic.
    If file_path is provided, sends the file (image, video, PDF, audio) with text as caption.
    """
    if file_path:
        return await _send_file(target, file_path, caption=text, topic_id=topic_id, account=account)
    return await _send_msg(target, text, reply_to_msg_id, topic_id, typing_delay, account)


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
    account: str = "default"
) -> Dict[str, Any]:
    """Perform action on existing messages:
    action: 'edit' (edit message text), 'delete' (revoke/delete messages), 'react' (add/clear emoji reaction), 'pin' (pin message), 'unpin' (unpin message or unpin_all), 'forward' (forward messages to to_chat), 'mark_read' (mark read up to max_id).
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
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


@mcp.tool()
async def telegram_set_typing(
    chat_id: str,
    action: str = "typing",
    account: str = "default"
) -> Dict[str, Any]:
    """Broadcast live typing or media presence indicator ('typing', 'photo', 'document', 'audio', 'cancel')."""
    return await _set_typing(chat_id, action, account)


# =========================================================================
# 2. DIALOGS, HISTORY & MEDIA RETRIEVAL
# =========================================================================

@mcp.tool()
async def telegram_list_dialogs(
    limit: int = 30,
    filter_type: str = "all",
    search_query: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """List recent conversations. filter_type can be 'all', 'groups', 'channels', 'users', or 'forums'."""
    return await _list_dialogs(limit, account, filter_type, search_query)


@mcp.tool()
async def telegram_get_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    account: str = "default"
) -> Dict[str, Any]:
    """Fetch message history from a chat with media_type metadata and pagination."""
    return await _get_hist(chat_id, limit, offset_id, account)


@mcp.tool()
async def telegram_search_messages(
    query: str,
    chat_id: Optional[str] = None,
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    """Search for messages containing a keyword within a specific chat or globally."""
    return await _search_msg(chat_id or "", query, limit, account)


@mcp.tool()
async def telegram_download_media(
    chat_id: str,
    message_id: int,
    output_dir: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Download photo, video, audio voice note, or document attachment to local disk."""
    return await _download_media(chat_id, message_id, output_dir, account)


@mcp.tool()
async def telegram_transcribe_voice(
    chat_id: str,
    message_id: int,
    account: str = "default"
) -> Dict[str, Any]:
    """Transcribe a voice note or video message into text using Groq Whisper (multi-key round-robin pool with RPM tracking). Also returns downloaded audio file path."""
    return await _transcribe_voice(chat_id, message_id, account)


@mcp.tool()
async def telegram_create_poll(
    chat_id: str,
    question: str,
    options: List[str],
    is_quiz: bool = False,
    correct_option_id: Optional[int] = None,
    explanation: Optional[str] = None,
    multiple_choice: bool = False,
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Create an interactive Telegram poll or quiz with multiple options."""
    return await _create_poll(chat_id, question, options, is_quiz, correct_option_id, explanation, multiple_choice, topic_id, account)


# =========================================================================
# 3. CONSOLIDATED FORUM, CHAT & PARTICIPANT MANAGEMENT
# =========================================================================

@mcp.tool()
async def telegram_forum_topic(
    chat_id: str,
    action: str = "list",
    title: Optional[str] = None,
    topic_id: Optional[int] = None,
    closed: Optional[bool] = None,
    query: Optional[str] = None,
    limit: int = 20,
    icon_color: Optional[int] = None,
    icon_emoji_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Manage supergroup forum topics.
    action: 'list' (search/list topics), 'create' (create new topic with title), 'edit' (rename or close/reopen topic).
    """
    if action == "create":
        if not title:
            return {"success": False, "error": "title required to create forum topic"}
        return await _create_forum_topic(chat_id, title, icon_color, icon_emoji_id, account)
    elif action == "edit":
        if topic_id is None:
            return {"success": False, "error": "topic_id required to edit forum topic"}
        return await _edit_forum_topic(chat_id, topic_id, title, icon_emoji_id, closed, account)
    else:
        return await _get_forum_topics(chat_id, query, limit, account)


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
    account: str = "default"
) -> Dict[str, Any]:
    """Unified group, channel, and chat administration tool.
    action: 'get_info', 'create' (group or channel), 'update' (title/topic/photo), 'get_invite_link', 'join', 'leave', 'add_users', 'kick', 'ban', 'unban', 'promote', 'demote', 'ban_spammer'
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
        if topic:
            results["topic"] = await _set_chat_topic(chat_id, topic, account)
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
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}



# =========================================================================
# 4. USER SETTINGS, MODERATION & SYSTEM STATUS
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
        # Default: get_profile
        target = user_id or query
        if not target:
            return await _get_me(account)
        return await _get_user_profile(target, account)


@mcp.tool()
async def telegram_bot_post(
    chat_id: str,
    text: str,
    buttons: Optional[List[Dict[str, str]]] = None,
    document_path: Optional[str] = None,
    photo_url: Optional[str] = None,
    pin: bool = False
) -> Dict[str, Any]:
    """Broadcast an official announcement, PDF report, or image with interactive buttons via the official Bot API, with optional pinning."""
    if document_path:
        res = await _bot_send_document(chat_id, document_path, caption=text)
    else:
        res = await _bot_send_post(chat_id, text, buttons=buttons, photo_url=photo_url)

    if pin and res.get("success") and res.get("message_id"):
        await _bot_pin_msg(chat_id, res["message_id"])
        res["pinned"] = True
    return res


@mcp.tool()
async def telegram_get_status(account: str = "default") -> Dict[str, Any]:
    """Inspect connection health for Telegram user accounts, official Bot, and Groq Whisper transcriber pool."""
    accounts = await _get_accounts_status(account)
    pool = await _get_transcriber_pool_status()
    return {
        "success": True,
        "accounts": accounts,
        "speech_to_text_pool": pool
    }


if __name__ == "__main__":
    mcp.run()
