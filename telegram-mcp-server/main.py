import asyncio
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
# 1. MESSAGING & CONVERSATION TOOLS
# =========================================================================

@mcp.tool()
async def telegram_send_message(
    target: str,
    text: str,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    typing_delay: Optional[float] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Send a message on Telegram to a @username, phone number, chat ID, or forum topic.
    
    Args:
        target: Recipient @username, phone number (+91...), or numeric chat/channel ID.
        text: Message content (Markdown or plain text).
        reply_to_msg_id: Optional message ID to reply directly to.
        topic_id: Optional topic ID if sending to a forum supergroup.
        typing_delay: Optional delay in seconds simulating typing presence (default: random 10-20s). Pass 0 to send instantly.
        account: Account identifier (e.g. 'default', 'account_1', 'account_2').
    """
    return await _send_msg(target, text, reply_to_msg_id, topic_id, typing_delay, account)


@mcp.tool()
async def telegram_send_file(
    chat_id: str,
    file_path: str,
    caption: str = "",
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Send an image, PDF document, voice audio, or file attachment to a Telegram chat with caption.
    
    Args:
        chat_id: Recipient username, phone number, or chat ID.
        file_path: Local absolute or relative path to the file.
        caption: Optional text caption for the file.
        topic_id: Optional forum topic thread ID.
        account: Account identifier.
    """
    return await _send_file(chat_id, file_path, caption, topic_id, account)


@mcp.tool()
async def telegram_react_to_message(
    chat_id: str,
    message_id: int,
    emoji: str = "👍",
    account: str = "default"
) -> Dict[str, Any]:
    """React with an emoji (e.g. 👍, ❤️, 🔥, 🚀, 👏) to any Telegram message, or pass emoji='' to remove.
    
    Args:
        chat_id: Target chat username or numeric ID.
        message_id: ID of the message to react to.
        emoji: Emoji string (e.g. '👍', '❤️', '🔥') or empty string '' to remove reaction.
        account: Account identifier.
    """
    return await _react_msg(chat_id, message_id, emoji, account)


@mcp.tool()
async def telegram_set_typing(
    chat_id: str,
    action: str = "typing",
    duration: float = 3.0,
    account: str = "default"
) -> Dict[str, Any]:
    """Simulate human presence in Telegram: 'typing', 'record-audio', 'upload-photo', 'upload-document'.
    
    Args:
        chat_id: Target chat or user.
        action: Presence action: 'typing', 'record-audio', 'upload-photo', 'upload-document'.
        duration: Seconds to show status (default 3.0s).
        account: Account identifier.
    """
    return await _set_typing(chat_id, action, duration, account)


@mcp.tool()
async def telegram_mark_read(
    chat_id: str,
    max_id: Optional[int] = None,
    message_ids: Optional[List[int]] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Mark incoming Telegram messages as read, triggering double ticks (seen) for the sender.
    
    Args:
        chat_id: Target chat or user.
        max_id: Optional message ID up to which to mark as read.
        message_ids: Optional specific list of message IDs to mark as read.
        account: Account identifier.
    """
    return await _mark_read(chat_id, max_id, message_ids, account)


@mcp.tool()
async def telegram_list_dialogs(
    limit: int = 50,
    dialog_type: Optional[str] = None,
    query: Optional[str] = None,
    unread_only: bool = False,
    expand_topics: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """List Telegram conversations with powerful filters by type, title keyword, unread count, and forum topics.
    
    Args:
        limit: Maximum number of dialogs to retrieve (default 50).
        dialog_type: Filter by 'group', 'channel', 'direct' (DMs), 'forum', or 'bot'.
        query: Search filter by title or group name (e.g. 'SSB', 'Marketing').
        unread_only: If True, only returns dialogs with unread messages.
        expand_topics: If True, expands community supergroups to include individual forum topics.
        account: Account identifier.
    """
    return await _list_dialogs(limit, dialog_type, query, unread_only, expand_topics, account)


@mcp.tool()
async def telegram_get_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    account: str = "default"
) -> Dict[str, Any]:
    """Retrieve message history from a Telegram chat with pagination.
    
    Args:
        chat_id: Username (@username) or chat ID.
        limit: Number of messages to retrieve (default 20).
        offset_id: Message ID offset for backward pagination.
        account: Account identifier.
    """
    return await _get_hist(chat_id, limit, offset_id, account)


@mcp.tool()
async def telegram_search_messages(
    chat_id: str,
    query: str,
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    """Search for messages containing a query keyword within a Telegram chat.
    
    Args:
        chat_id: Target chat to search within.
        query: Keyword or search phrase.
        limit: Maximum results (default 20).
        account: Account identifier.
    """
    return await _search_msg(chat_id, query, limit, account)


@mcp.tool()
async def telegram_forward_messages(
    from_chat: str,
    message_ids: List[int],
    to_chat: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Forward one or more messages from one Telegram chat to another.
    
    Args:
        from_chat: Source chat username or ID.
        message_ids: List of message IDs to forward.
        to_chat: Destination chat username or ID.
        account: Account identifier.
    """
    return await _forward_msg(from_chat, message_ids, to_chat, account)


@mcp.tool()
async def telegram_delete_messages(
    chat_id: str,
    message_ids: List[int],
    revoke: bool = True,
    account: str = "default"
) -> Dict[str, Any]:
    """Delete messages from a Telegram chat.
    
    Args:
        chat_id: Target chat username or ID.
        message_ids: List of message IDs to delete.
        revoke: If True, deletes for everyone; if False, deletes only for yourself.
        account: Account identifier.
    """
    return await _delete_msg(chat_id, message_ids, revoke, account)


@mcp.tool()
async def telegram_pin_message(
    chat_id: str,
    message_id: int,
    notify: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """Pin an important message in a Telegram group, channel, or supergroup.
    
    Args:
        chat_id: Target chat username or ID.
        message_id: ID of the message to pin.
        notify: Whether to send silent notification or notify all members (default False).
        account: Account identifier.
    """
    return await _pin_msg(chat_id, message_id, notify, account)


@mcp.tool()
async def telegram_unpin_message(
    chat_id: str,
    message_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Unpin a message in a Telegram chat, or unpin all pinned messages if message_id is None.
    
    Args:
        chat_id: Target chat username or ID.
        message_id: Optional message ID to unpin. If None, unpins all pinned messages.
        account: Account identifier.
    """
    return await _unpin_msg(chat_id, message_id, account)


# =========================================================================
# 2. GROUP & CHANNEL MANAGEMENT TOOLS
# =========================================================================

@mcp.tool()
async def telegram_get_chat_info(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Inspect metadata, permissions, and participants count of a Telegram chat or group.
    
    Args:
        chat_id: Target username (@username) or chat ID.
        account: Account identifier.
    """
    return await _get_chat_info(chat_id, account)


@mcp.tool()
async def telegram_create_group(
    title: str,
    users: Optional[List[str]] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Create a new Telegram supergroup / community parent and invite initial users.
    
    Args:
        title: Title/name of the new group.
        users: Optional list of @usernames or phone numbers to invite.
        account: Account identifier.
    """
    return await _create_group(title, users or [], account)


@mcp.tool()
async def telegram_create_channel(
    title: str,
    about: str = "",
    is_megagroup: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """Create a public or private Telegram broadcast Channel (or supergroup if is_megagroup=True).
    
    Args:
        title: Channel title.
        about: Description or topic of the channel.
        is_megagroup: If True, creates a supergroup; if False, creates a broadcast channel.
        account: Account identifier.
    """
    return await _create_channel(title, about, is_megagroup, account)


@mcp.tool()
async def telegram_join_channel(
    link_or_username: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Join a public Telegram channel/group (@channel) or private invite link (t.me/+...).
    
    Args:
        link_or_username: Public username (@channel) or invite link (t.me/+...).
        account: Account identifier.
    """
    return await _join_channel(link_or_username, account)


@mcp.tool()
async def telegram_add_participants(
    chat_id: str,
    users: List[str],
    account: str = "default"
) -> Dict[str, Any]:
    """Add contacts or users to an existing group or channel.
    
    Args:
        chat_id: Target chat ID or username.
        users: List of @usernames or phone numbers to add.
        account: Account identifier.
    """
    return await _add_participants(chat_id, users, account)


@mcp.tool()
async def telegram_manage_participants(
    chat_id: str,
    user: str,
    action: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Manage group members: 'kick' (remove), 'ban' (blacklist), 'promote' (make admin), or 'demote'.
    
    Args:
        chat_id: Target group ID or username.
        user: Target user @username, phone number, or user ID.
        action: 'kick', 'ban', 'promote', or 'demote'.
        account: Account identifier.
    """
    return await _manage_participants(chat_id, user, action, account)


@mcp.tool()
async def telegram_ban_and_clean_spammer(
    chat_id: str,
    spammer: str,
    message_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """1-Click Anti-Spam Moderation: Revokes/deletes offending spam message for everyone and kicks/bans the spammer.
    
    Args:
        chat_id: Target group or channel ID.
        spammer: Offending spammer's @username or user ID.
        message_id: Optional offending message ID to delete for everyone.
        account: Account identifier.
    """
    return await _ban_spammer(chat_id, spammer, message_id, account)


@mcp.tool()
async def telegram_get_invite_link(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Retrieve or export public invite link (https://t.me/...) for a chat or channel.
    
    Args:
        chat_id: Target chat ID or username.
        account: Account identifier.
    """
    return await _get_invite_link(chat_id, account)


@mcp.tool()
async def telegram_set_chat_title(
    chat_id: str,
    title: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Change or rename a Telegram group or channel's subject/title.
    
    Args:
        chat_id: Target chat ID or username.
        title: New title string.
        account: Account identifier.
    """
    return await _set_chat_title(chat_id, title, account)


@mcp.tool()
async def telegram_set_chat_topic(
    chat_id: str,
    topic: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Change or update a Telegram group or channel's description / about section.
    
    Args:
        chat_id: Target chat ID or username.
        topic: Description or about text.
        account: Account identifier.
    """
    return await _set_chat_topic(chat_id, topic, account)


@mcp.tool()
async def telegram_set_chat_photo(
    chat_id: str,
    photo_path: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Update a group or channel's profile avatar/photo using a local image file.
    
    Args:
        chat_id: Target chat ID or username.
        photo_path: Local path to an image file (JPEG/PNG).
        account: Account identifier.
    """
    return await _set_chat_photo(chat_id, photo_path, account)


# =========================================================================
# 3. CONTACT DISCOVERY & IDENTITY TOOLS
# =========================================================================

@mcp.tool()
async def telegram_search_contacts(
    query: str,
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    """Search Telegram global users and contacts by name or username.
    
    Args:
        query: Name or username to search for.
        limit: Maximum results (default 20).
        account: Account identifier.
    """
    return await _search_contacts(query, limit, account)


@mcp.tool()
async def telegram_get_me(
    account: str = "default"
) -> Dict[str, Any]:
    """Get current logged-in Telegram user account profile details.
    
    Args:
        account: Account identifier.
    """
    return await _get_me(account)


# =========================================================================
# 4. OFFICIAL BOT MANAGED POST & ANNOUNCEMENT TOOLS
# =========================================================================

@mcp.tool()
async def telegram_bot_send_post(
    chat_id: str,
    text: str,
    parse_mode: str = "HTML",
    topic_id: Optional[int] = None,
    disable_preview: bool = False,
    bot_token: Optional[str] = None
) -> Dict[str, Any]:
    """Broadcast an official managed announcement post using the official Bot (@SSBCoreAI_Defence_bot).
    Bypasses user account limits and displays the official verified bot badge in public channels/supergroups.
    
    Args:
        chat_id: Target username (e.g. '@ssbchannel'), numeric chat ID, or user ID.
        text: Announcement text (supports HTML or Markdown).
        parse_mode: 'HTML' (default) or 'Markdown'.
        topic_id: Optional forum topic thread ID.
        disable_preview: Disable web link previews.
        bot_token: Optional bot token override.
    """
    return await _bot_send_post(chat_id, text, parse_mode, topic_id, disable_preview, bot_token)


@mcp.tool()
async def telegram_bot_send_document(
    chat_id: str,
    document_path_or_url: str,
    filename: Optional[str] = None,
    caption: str = "",
    topic_id: Optional[int] = None,
    bot_token: Optional[str] = None
) -> Dict[str, Any]:
    """Broadcast an official PDF brief, study notes, or document directly via the official Bot.
    
    Args:
        chat_id: Target channel/group username or numeric ID.
        document_path_or_url: Local file path OR public http/https URL of the PDF/document.
        filename: Optional custom filename display (e.g. 'Daily_Current_Affairs.pdf').
        caption: Optional caption to display below the document.
        topic_id: Optional forum thread ID.
        bot_token: Optional bot token override.
    """
    return await _bot_send_document(chat_id, document_path_or_url, filename, caption, topic_id, bot_token)


@mcp.tool()
async def telegram_bot_pin_message(
    chat_id: str,
    message_id: int,
    notify: bool = True,
    bot_token: Optional[str] = None
) -> Dict[str, Any]:
    """Pin an official announcement message in a Telegram group/channel via the official Bot.
    
    Args:
        chat_id: Target channel or group ID.
        message_id: Message ID to pin.
        notify: Whether to notify members.
        bot_token: Optional bot token override.
    """
    return await _bot_pin_msg(chat_id, message_id, notify, bot_token)


@mcp.tool()
async def telegram_get_accounts_status(
    account: str = "default"
) -> Dict[str, Any]:
    """Check live connection and authorization status of user accounts and official Bot.
    
    Args:
        account: Account identifier to inspect.
    """
    return await _get_accounts_status(account)


@mcp.tool()
async def telegram_download_media(
    chat_id: str,
    message_id: int,
    output_dir: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Download photo, video, audio voice note, or document from a Telegram message to local disk.
    
    Args:
        chat_id: Target chat or user.
        message_id: ID of the message containing media.
        output_dir: Optional custom directory to save media file.
        account: Account identifier.
    """
    return await _download_media(chat_id, message_id, output_dir, account)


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
    """Create an interactive Telegram poll or quiz question with multiple choice options in a group/channel.
    
    Args:
        chat_id: Target group or channel ID.
        question: The question text for the poll or quiz.
        options: List of 2 to 10 answer options.
        is_quiz: Set to True for Quiz mode (where one answer is designated correct).
        correct_option_id: 0-indexed ID of the correct option (required if is_quiz=True).
        explanation: Optional explanation text shown to user when they pick an answer in quiz mode.
        multiple_choice: Allow users to pick multiple options (only if is_quiz=False).
        topic_id: Optional forum community topic ID.
        account: Account identifier.
    """
    return await _create_poll(chat_id, question, options, is_quiz, correct_option_id, explanation, multiple_choice, topic_id, account)


@mcp.tool()
async def telegram_get_user_profile(
    user_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Retrieve full user profile including bio/about, common groups count, username, and identity.
    
    Args:
        user_id: Username (@username), phone number, or numeric user ID.
        account: Account identifier.
    """
    return await _get_user_profile(user_id, account)


@mcp.tool()
async def telegram_edit_message(
    chat_id: str,
    message_id: int,
    text: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Edit the text of an existing message sent by this account in a Telegram chat.
    
    Args:
        chat_id: Chat username (@username) or chat ID.
        message_id: Numeric message ID to edit.
        text: New updated message text (Markdown or plain text).
        account: Account identifier.
    """
    return await _edit_msg(chat_id, message_id, text, account)


@mcp.tool()
async def telegram_create_forum_topic(
    chat_id: str,
    title: str,
    icon_color: Optional[int] = None,
    icon_emoji_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Create a new discussion forum topic thread in a Telegram supergroup with topics enabled.
    
    Args:
        chat_id: Supergroup @username or numeric channel ID.
        title: Title/name of the new forum topic.
        icon_color: Optional RGB color integer for the topic icon.
        icon_emoji_id: Optional custom emoji document ID for the topic icon.
        account: Account identifier.
    """
    return await _create_forum_topic(chat_id, title, icon_color, icon_emoji_id, account)


@mcp.tool()
async def telegram_edit_forum_topic(
    chat_id: str,
    topic_id: int,
    title: Optional[str] = None,
    icon_emoji_id: Optional[int] = None,
    closed: Optional[bool] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Edit, rename, or close/reopen a forum topic thread in a Telegram supergroup.
    
    Args:
        chat_id: Supergroup @username or numeric channel ID.
        topic_id: Numeric ID of the forum topic thread.
        title: Optional new title for the topic.
        icon_emoji_id: Optional custom emoji document ID.
        closed: Set to True to close/lock the topic thread, or False to reopen it.
        account: Account identifier.
    """
    return await _edit_forum_topic(chat_id, topic_id, title, icon_emoji_id, closed, account)


@mcp.tool()
async def telegram_get_forum_topics(
    chat_id: str,
    query: Optional[str] = None,
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    """List forum topic threads in a Telegram supergroup with search query and pagination.
    
    Args:
        chat_id: Supergroup @username or numeric channel ID.
        query: Optional search keyword to filter topic titles.
        limit: Maximum number of topics to retrieve (default: 20).
        account: Account identifier.
    """
    return await _get_forum_topics(chat_id, query, limit, account)


@mcp.tool()
async def telegram_leave_chat(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Leave a Telegram group, supergroup, or channel.
    
    Args:
        chat_id: Group, supergroup, or channel @username or ID to leave.
        account: Account identifier.
    """
    return await _leave_chat(chat_id, account)


@mcp.tool()
async def telegram_mute_chat(
    chat_id: str,
    mute_minutes: Optional[int] = None,
    mute_forever: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """Mute notification alerts from a Telegram group, channel, or direct message chat.
    
    Args:
        chat_id: Chat @username or ID to mute.
        mute_minutes: Number of minutes to mute (e.g. 60 for 1 hour, 480 for 8 hours).
        mute_forever: Set to True to permanently silence notifications.
        account: Account identifier.
    """
    return await _mute_chat(chat_id, mute_minutes, mute_forever, account)


@mcp.tool()
async def telegram_unmute_chat(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Unmute notification alerts from a previously muted Telegram chat.
    
    Args:
        chat_id: Chat @username or ID to unmute.
        account: Account identifier.
    """
    return await _unmute_chat(chat_id, account)


@mcp.tool()
async def telegram_block_user(
    user_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Block a user on Telegram to prevent incoming direct messages and calls.
    
    Args:
        user_id: Username (@username), phone number, or numeric user ID to block.
        account: Account identifier.
    """
    return await _block_user(user_id, account)


@mcp.tool()
async def telegram_unblock_user(
    user_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Unblock a previously blocked user on Telegram.
    
    Args:
        user_id: Username (@username), phone number, or numeric user ID to unblock.
        account: Account identifier.
    """
    return await _unblock_user(user_id, account)


@mcp.tool()
async def telegram_transcribe_voice(
    chat_id: str,
    message_id: int,
    account: str = "default"
) -> Dict[str, Any]:
    """Transcribe a voice note or video message in Telegram into text using native Telegram speech-to-text or Whisper.
    
    Args:
        chat_id: Chat username (@username) or numeric chat ID.
        message_id: Numeric message ID containing the voice note or audio.
        account: Account identifier.
    """
    return await _transcribe_voice(chat_id, message_id, account)


@mcp.tool()
async def telegram_get_transcriber_pool_status() -> Dict[str, Any]:
    """Inspect active Groq API keys, current RPM requests, and rate limit cooldown health for speech-to-text."""
    return await _get_transcriber_pool_status()


if __name__ == "__main__":
    mcp.run()




