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
    bot_get_me as _bot_get_me,
    interact_with_bot as _interact_with_bot,
    get_accounts_status as _get_accounts_status,
)



# =========================================================================
# 1. CORE MESSAGING TOOLS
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
    """
    Send a text message or media attachment to any Telegram recipient with optional typing simulation and inline buttons.

    WHEN TO USE:
    - Sending direct messages (DMs) to candidates, students, or contacts on Telegram.
    - Posting announcements, study schedules, or SSB interview advice into channels or groups.
    - Replying to a specific message thread or posting inside a forum topic thread (subgroup).
    - Broadcasting official posts with clickable inline URL buttons via the Bot API.

    ARGUMENTS:
    - target / recipient (str, required): Destination entity. Accepts:
      * Public username: '@candidate_username' or '@pehla_kadam_ssb'
      * Numeric chat ID: '-1001987654321' (channel/supergroup) or '123456789' (user)
      * International phone number: '+919876543210'
    - text / message (str, required): Text body or media caption. Supports HTML formatting (<b>bold</b>, <i>italic</i>, <code>code</code>, <a href="...">link</a>).
    - file_path / media_path / media_url (str, optional): Local file path or URL to an image, PDF, audio, or video file.
    - reply_to_msg_id (int, optional): Message ID to reply to directly.
    - topic_id (int, optional): Specific forum topic / thread ID in a forum-enabled supergroup.
    - typing_delay (float, optional): Seconds of typing presence to simulate before sending (default: realistic human delay of 10-20s, or 0 to send immediately).
    - buttons (list of dict, optional): List of inline keyboard buttons for official bot broadcasts, e.g. [{"text": "Visit Site", "url": "https://example.com"}].
    - account (str, optional): Account profile to use (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if dispatched successfully.
    - message_id (int): ID of the sent message in Telegram.
    - chat_id (int): Resolved chat identifier.
    - date (str): ISO timestamp of dispatch.
    - text (str): Final message body sent.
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


@mcp.tool()
async def telegram_send_file(
    chat_id: str,
    file_path: str,
    caption: str = "",
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Send a document, image, PDF, audio voice note, or video file to a Telegram chat or forum topic.

    WHEN TO USE:
    - Uploading study material, SSB mock test papers, OIR question sets, or PPDT sample sheets.
    - Sending screenshots, infographics, or reports to candidates or groups.
    - Sharing audio recordings or files directly.

    ARGUMENTS:
    - chat_id (str, required): Destination chat username (@channel), group ID (-100...), or phone number.
    - file_path (str, required): Absolute or relative filesystem path to the file to upload (e.g. 'store/downloads/ppdt_stimulus.jpg').
    - caption (str, optional): Text caption to accompany the file. Supports HTML formatting.
    - topic_id (int, optional): Forum topic / thread ID if sending to a specific topic inside a supergroup forum.
    - account (str, optional): Telegram account to use (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if file was uploaded and sent.
    - message_id (int): Telegram message ID of the uploaded file.
    - file_name (str): Name of the file sent.
    """
    return await _send_file(chat_id, file_path, caption=caption, topic_id=topic_id, account=account)


@mcp.tool()
async def telegram_download_media(
    chat_id: str,
    message_id: int,
    output_dir: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Download any media attachment (photo, PPDT/TAT stimulus image, screenshot, audio voice note,
    PDF question paper, or document) from a Telegram message directly onto local disk.

    WHEN TO USE:
    - Extracting real SSB board test photos (e.g., PPDT pictures, TAT stimulus images from Pehla Kadam or SSB channels).
    - Saving candidate audio voice notes for transcription, speech evaluation, or pronunciation analysis.
    - Downloading study material PDFs, daily current affairs briefs, or screenshot reports.
    - Whenever get_history or search_messages indicates a message has has_media=True.

    ARGUMENTS:
    - chat_id (str, required): The username (@channel), chat ID (-100...), or user ID where the message is located.
    - message_id (int, required): Numeric ID of the message containing the media (obtained via telegram_get_history or telegram_search_messages).
    - output_dir (str, optional): Directory path to save the downloaded file. Defaults to 'store/telegram_downloads' or 'extracted_media/telegram'.
    - account (str, optional): Telegram account to use (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if download succeeded.
    - file_path (str): Absolute filesystem path to the downloaded file on local disk ready to view, read, or process.
    - message_id (int): Message ID downloaded.
    - chat_id (int): Chat identifier.
    - media_type (str): Type of media (e.g. 'MessageMediaPhoto', 'MessageMediaDocument').
    """
    return await _download_media(chat_id, message_id, output_dir, account)


@mcp.tool()
async def telegram_edit_message(
    chat_id: str,
    message_id: int,
    text: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Edit the text content or caption of an existing Telegram message previously sent by the account.

    WHEN TO USE:
    - Correcting typos, updating live announcement details, or appending new test links.
    - Updating a status tracker or dashboard message without sending a new message.

    ARGUMENTS:
    - chat_id (str, required): The chat ID, channel username (@channel), or user ID.
    - message_id (int, required): Numeric message ID to edit.
    - text (str, required): New replacement text. Supports HTML markup.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if edited successfully.
    - message_id (int): The edited message ID.
    - text (str): The updated text content.
    """
    return await _edit_msg(chat_id, message_id, text, account)


@mcp.tool()
async def telegram_delete_message(
    chat_id: str,
    message_id: Optional[int] = None,
    message_ids: Optional[List[int]] = None,
    revoke: bool = True,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Permanently delete one or more messages from a Telegram chat, group, or channel.

    WHEN TO USE:
    - Moderating group content: deleting spam, offensive messages, or unauthorized links.
    - Removing outdated announcements or accidental posts.
    - Cleaning up automated messages after an interview or test session concludes.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or channel username.
    - message_id (int, optional): Single message ID to delete.
    - message_ids (list of int, optional): List of message IDs to delete in bulk.
    - revoke (bool, optional): If True (default), deletes the message for everyone in the chat (both sender and recipients).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if deleted.
    - deleted_count (int): Number of messages deleted.
    """
    mids = message_ids or ([message_id] if message_id is not None else [])
    if not mids:
        return {"success": False, "error": "message_id or message_ids required for delete"}
    return await _delete_msg(chat_id, mids, revoke, account)


@mcp.tool()
async def telegram_forward_messages(
    chat_id: str,
    to_chat: str,
    message_id: Optional[int] = None,
    message_ids: Optional[List[int]] = None,
    topic_id: Optional[int] = None,
    drop_author: bool = False,
    silent: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Forward one or more messages from any source Telegram chat/channel/group to any destination chat/channel/group.

    WHEN TO USE:
    - Forwarding messages from one group to another (e.g. from an intake discussion group to a mentor review group).
    - Relaying SSB updates, board questions, or exam notices from public channels into student batch groups or forum topics.
    - Copying/reposting messages without the 'Forwarded from' header by setting drop_author=True.
    - Forwarding directly into a specific forum topic thread inside a supergroup forum (topic_id).

    ARGUMENTS:
    - chat_id (str, required): Source chat ID, supergroup ID (-100...), or channel username where original messages reside.
    - to_chat (str, required): Destination chat ID, supergroup ID, channel username (@channel), or user ID to receive the forwarded messages.
    - message_id (int, optional): Single numeric message ID to forward.
    - message_ids (list of int, optional): List of numeric message IDs to forward together in bulk, preserving sequential order.
    - topic_id (int, optional): Destination forum topic / thread ID if forwarding directly into a specific topic thread inside a supergroup.
    - drop_author (bool, optional): If True, strips the original sender's 'Forwarded from' attribution header (clones/reposts clean copy).
    - silent (bool, optional): If True, sends without triggering an audible push notification on members' devices.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if forwarded successfully.
    - from_chat (str): Source chat identifier.
    - to_chat (str): Destination chat identifier.
    - topic_id (int or None): Target topic thread ID if specified.
    - drop_author (bool): Whether original author attribution was stripped.
    - forwarded_count (int): Count of messages forwarded.
    - forwarded_ids (list of int): New message IDs created in the destination chat.
    """
    mids = message_ids or ([message_id] if message_id is not None else [])
    if not mids:
        return {"success": False, "error": "message_id or message_ids required for forward"}
    return await _forward_msg(chat_id, mids, to_chat, topic_id=topic_id, drop_author=drop_author, silent=silent, account=account)


@mcp.tool()
async def telegram_react_to_message(
    chat_id: str,
    message_id: int,
    reaction: str = "👍",
    account: str = "default"
) -> Dict[str, Any]:
    """
    Add or remove an emoji reaction on a specific Telegram message.

    WHEN TO USE:
    - Acknowledging candidate submissions (e.g. '👍', '❤️', '🔥', '👏', '🎉', '💡', '✅').
    - Providing subtle, non-intrusive feedback on student practice answers.
    - Clearing a reaction by passing reaction="" (empty string).

    ARGUMENTS:
    - chat_id (str, required): Chat ID or channel username.
    - message_id (int, required): Numeric ID of the message to react to.
    - reaction (str, optional): Emoji reaction to apply (default: '👍'). Set to empty string "" to clear reaction.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with success status and applied reaction.
    """
    return await _react_msg(chat_id, message_id, reaction, account)


@mcp.tool()
async def telegram_pin_message(
    chat_id: str,
    message_id: int,
    notify: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Pin an important message to the top of a Telegram group, supergroup, or channel.

    WHEN TO USE:
    - Pinning crucial notices, batch guidelines, SSB test rules, or Zoom/Google Meet links.
    - Highlighting weekly assignments or daily practice schedules.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or channel username.
    - message_id (int, required): Numeric message ID to pin.
    - notify (bool, optional): If True, sends a push notification to all group members about the pinned message (default: False to avoid noise).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming the message was pinned.
    """
    return await _pin_msg(chat_id, message_id, notify, account)


@mcp.tool()
async def telegram_unpin_message(
    chat_id: str,
    message_id: Optional[int] = None,
    unpin_all: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Unpin a specific message or clear all pinned messages from a Telegram chat.

    WHEN TO USE:
    - Removing expired notices, past meeting links, or completed test instructions from the group header.
    - Clearing all pinned messages during a batch transition or seasonal reset.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or channel username.
    - message_id (int, optional): Specific message ID to unpin. If unpin_all=True or omitted, clears all pins.
    - unpin_all (bool, optional): Set to True to unpin every pinned message in the chat.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming unpin operation.
    """
    mid = None if unpin_all else message_id
    return await _unpin_msg(chat_id, mid, account)


@mcp.tool()
async def telegram_mark_as_read(
    chat_id: str,
    max_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Mark messages in a Telegram conversation as read up to a specified message ID.

    WHEN TO USE:
    - Clearing unread badge counters after ingesting or processing incoming candidate inquiries.
    - Simulating natural reading flow when monitoring channels or candidate batches.

    ARGUMENTS:
    - chat_id (str, required): Target chat ID, username, or phone number.
    - max_id (int, optional): Mark read up to this message ID. If omitted or 0, marks all messages read.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming messages were marked read.
    """
    return await _mark_read(chat_id, max_id, account)


@mcp.tool()
async def telegram_set_typing(
    chat_id: str,
    action: str = "typing",
    duration: float = 3.0,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Simulate live human activity presence (typing, recording audio, uploading document) in a chat.

    WHEN TO USE:
    - Showing a natural 'typing...' indicator while an AI agent prepares a thoughtful answer or grades a TAT/WAT test.
    - Showing 'recording audio...' before sending a voice note.
    - Showing 'uploading document...' before sending a large test PDF.

    ARGUMENTS:
    - chat_id (str, required): Target chat ID or username.
    - action (str, optional): Presence action: 'typing', 'record-audio', 'upload-photo', 'upload-document' (default: 'typing').
    - duration (float, optional): Seconds to maintain the presence status (min 0.5s, max 10.0s, default 3.0s).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming presence simulation.
    """
    return await _set_typing(chat_id, action, duration, account)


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
    """
    Create an interactive native Telegram poll or graded quiz inside a group, channel, or forum topic.

    WHEN TO USE:
    - Running daily SSB General Knowledge, Current Affairs, or OIR practice quizzes.
    - Polling students on preferred live session timings, mock interview schedules, or feedback.
    - Creating interactive test challenges inside forum topic threads.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or channel username.
    - question (str, required): The poll question text (e.g. 'What is the full form of OIR in SSB?').
    - options (list of str, required): List of 2 to 10 answer options (e.g. ['Officer Intelligence Rating', 'Online Interview Record', 'Officer Intake Review']).
    - is_quiz (bool, optional): If True, creates a graded quiz where only one correct option is accepted and shows celebratory confetti on correct answer.
    - correct_option_id (int, optional): Zero-indexed index of the correct option (0 for first option, 1 for second, etc.). Required if is_quiz=True.
    - explanation (str, optional): Explanation text revealed to candidates after they submit their answer.
    - multiple_choice (bool, optional): If True, allows voting for multiple options (only valid for polls, not quizzes).
    - topic_id (int, optional): Forum topic thread ID if posting inside a specific topic.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if created.
    - message_id (int): Telegram message ID containing the poll.
    - poll_id (int): Unique poll ID.
    - question (str): The question asked.
    - options_count (int): Number of options provided.
    - is_quiz (bool): Whether it was created as a quiz.
    """
    return await _create_poll(chat_id, question, options, is_quiz, correct_option_id, explanation, multiple_choice, topic_id, account)


@mcp.tool()
async def telegram_transcribe_voice(
    chat_id: str,
    message_id: int,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Transcribe a Telegram voice note or video note audio into clean text using Groq Whisper.

    WHEN TO USE:
    - Transcribing candidate audio answers during PPDT narration, lecturette practice, or personal interview mocks.
    - Converting incoming student voice queries into text so an AI agent can analyze and reply.
    - Transcribing mentor audio guidance for text archiving and searchable indexing.

    ARGUMENTS:
    - chat_id (str, required): The chat ID or username where the voice note was sent.
    - message_id (int, required): Numeric ID of the message containing the voice note.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if transcribed.
    - text (str): Complete transcribed speech text.
    - provider (str): Transcriber used ('groq_whisper' or 'telegram_native').
    - model (str): Whisper model name (whisper-large-v3-turbo).
    - audio_file (str): Local path to downloaded audio file (guaranteed fallback even if transcription limits hit).
    """
    return await _transcribe_voice(chat_id, message_id, account)


# =========================================================================
# 2. CONVERSATIONS & CHAT HISTORY TOOLS
# =========================================================================

@mcp.tool()
async def telegram_list_dialogs(
    limit: int = 50,
    filter_type: str = "all",
    search_query: Optional[str] = None,
    unread_only: bool = False,
    expand_topics: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    List conversations (chats, channels, supergroups, forums, candidate DMs) with unread counts and last messages.

    WHEN TO USE:
    - Inspecting all active channels, groups, and candidate chats to find chat IDs and usernames.
    - Filtering by conversation type (e.g. only broadcast 'channels', only 'groups', only 'users' / DMs, or 'forums').
    - Searching dialog titles by keyword (e.g. search_query='Pehla Kadam' or 'SSB').
    - Expanding forum communities to discover all their child topic threads.

    ARGUMENTS:
    - limit (int, optional): Max dialogs to return (default: 50).
    - filter_type (str, optional): Filter by: 'all', 'groups', 'channels', 'users' (direct DMs), 'forums', or 'bot' (default: 'all').
    - search_query (str, optional): Keyword to match against chat titles or usernames.
    - unread_only (bool, optional): If True, only returns dialogs that have unread messages (unread_count > 0).
    - expand_topics (bool, optional): If True, queries and includes all sub-topic threads for forum supergroups.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True.
    - total (int): Number of dialogs returned.
    - dialogs (list): Array of dialog objects with id, title, username, type, unread_count, and last_message snippet.
    """
    return await _list_dialogs(limit=limit, dialog_type=filter_type, query=search_query, unread_only=unread_only, expand_topics=expand_topics, account=account)


@mcp.tool()
async def telegram_get_history(
    chat_id: str,
    query: Optional[str] = None,
    limit: int = 20,
    offset_id: int = 0,
    use_cache_only: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Fetch historical messages from any Telegram chat or channel with backward pagination and media metadata.

    WHEN TO USE:
    - Reading past messages from a channel (e.g. extracting SSB board questions, TAT stimuli, or candidate reports).
    - Checking previous conversation context with a candidate before replying.
    - Finding message IDs of photos, documents, or voice notes to download with telegram_download_media.
    - Paginating backwards through older messages using offset_id.

    ARGUMENTS:
    - chat_id (str, required): Target username (@channel), numeric ID (-100...), or phone number.
    - query (str, optional): Search keyword. If provided, filters messages matching this query.
    - limit (int, optional): Number of messages to retrieve (default: 20, max 100).
    - offset_id (int, optional): Message ID to start paginating backwards from (0 for latest messages).
    - use_cache_only (bool, optional): If True, reads exclusively from local SQLite database (instant response, zero rate limits).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True.
    - chat_id (str): Chat identifier.
    - count (int): Number of messages returned.
    - messages (list): Array of message objects with id, date, text, sender_name, has_media, media_type, media_filename, media_size_bytes.
    """
    if query:
        return await _search_msg(chat_id, query, limit, use_cache_only=use_cache_only, account=account)
    return await _get_hist(chat_id, limit, offset_id, use_cache_only=use_cache_only, account=account)


@mcp.tool()
async def telegram_search_messages(
    chat_id: str,
    query: str,
    limit: int = 20,
    use_cache_only: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Search messages inside a specific Telegram chat, channel, or group matching a keyword or phrase.

    WHEN TO USE:
    - Searching for specific SSB board numbers (e.g., '1 AFSB', '21 SSB Bhopal', '33 SSB', '4 AFSB Varanasi').
    - Searching for test types: 'PPDT', 'TAT', 'WAT', 'SRT', 'GTO', 'Interview', 'OIR'.
    - Searching for candidate names, roll numbers, or specific question topics.

    ARGUMENTS:
    - chat_id (str, required): Target username (@channel) or numeric ID (-100...).
    - query (str, required): The search keyword or phrase (e.g. 'PPDT picture' or '19 SSB Allahabad').
    - limit (int, optional): Max matching messages to return (default: 20).
    - use_cache_only (bool, optional): If True, searches local SQLite cache without hitting Telegram cloud API.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with matching message objects containing text, date, message ID, and media attachment tags.
    """
    return await _search_msg(chat_id, query, limit, use_cache_only=use_cache_only, account=account)


# =========================================================================
# 3. FORUM TOPICS & SUBGROUP TOOLS (TELEGRAM COMMUNITIES)
# =========================================================================

@mcp.tool()
async def telegram_create_forum_topic(
    chat_id: str,
    title: str,
    icon_color: Optional[int] = None,
    icon_emoji_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Create a new topic thread (subgroup) inside a Telegram forum-enabled supergroup.

    WHEN TO USE:
    - Structuring an SSB community into dedicated topic threads (e.g., '📌 PPDT Discussion', '🎯 OIR Practice', '🗣️ GD & Lecturette', '📝 TAT/WAT Feedback').
    - Creating individual candidate batch subgroups or cohort discussion threads.

    ARGUMENTS:
    - chat_id (str, required): Supergroup chat ID or username (must be a supergroup with forum mode enabled).
    - title (str, required): Title of the new topic thread (e.g. 'PPDT Practice Batch 2026').
    - icon_color (int, optional): RGB color for topic icon (e.g. 0x6FB9F0).
    - icon_emoji_id (int, optional): Custom emoji document ID for topic icon.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if created.
    - topic_id (int): Numeric topic ID (pass this as topic_id in telegram_send_message to post inside this thread).
    - title (str): Topic title.
    """
    return await _create_forum_topic(chat_id, title, icon_color, icon_emoji_id, account)


@mcp.tool()
async def telegram_edit_forum_topic(
    chat_id: str,
    topic_id: int,
    title: str = "",
    closed: Optional[bool] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Edit, rename, close, or reopen a forum topic thread in a supergroup.

    WHEN TO USE:
    - Renaming an active batch thread to reflect updated status (e.g. '[Active] Batch A' -> '[Archived] Batch A').
    - Closing a completed topic thread to prevent new messages from candidates.
    - Reopening a previously closed topic thread.

    ARGUMENTS:
    - chat_id (str, required): Supergroup chat ID or username.
    - topic_id (int, required): Topic ID to edit.
    - title (str, optional): New title for the topic thread.
    - closed (bool, optional): Set to True to close/lock the topic thread, False to reopen/unlock it.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming the topic update.
    """
    return await _edit_forum_topic(chat_id, topic_id, title, closed=closed, account=account)


@mcp.tool()
async def telegram_get_forum_topics(
    chat_id: str,
    query: Optional[str] = None,
    limit: int = 50,
    account: str = "default"
) -> Dict[str, Any]:
    """
    List all forum topic threads (subgroups) inside a Telegram supergroup forum.

    WHEN TO USE:
    - Discovering available topic threads in a community to find the correct topic_id for posting.
    - Checking open vs closed topic threads in candidate batches.

    ARGUMENTS:
    - chat_id (str, required): Supergroup chat ID or username.
    - query (str, optional): Keyword to filter topic titles.
    - limit (int, optional): Max topics to retrieve (default: 50).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True.
    - chat_id (str): Chat identifier.
    - count (int): Number of topics returned.
    - topics (list): Array of topic objects with id, title, icon_color, is_closed.
    """
    return await _get_forum_topics(chat_id, query=query, limit=limit, account=account)


# =========================================================================
# 4. GROUPS, CHANNELS & COMMUNITY MANAGEMENT
# =========================================================================

@mcp.tool()
async def telegram_create_group(
    title: str,
    users: Optional[List[str]] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Create a new Telegram supergroup / community and optionally invite initial members.

    WHEN TO USE:
    - Creating a new candidate cohort group or mentoring batch.
    - Setting up a study group for a specific upcoming SSB board (e.g., '14 SSB Allahabad Nov 2026').

    ARGUMENTS:
    - title (str, required): Group name / title.
    - users (list of str, optional): Usernames or phone numbers of initial candidates to invite.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True.
    - id (int): Group chat ID.
    - title (str): Group title.
    - invite_link (str): Exported public/private invite link for joining.
    """
    return await _create_group(title, users or [], account=account)


@mcp.tool()
async def telegram_create_channel(
    title: str,
    about: str = "",
    is_megagroup: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Create a new Telegram broadcast Channel (where only admins can post) or supergroup.

    WHEN TO USE:
    - Launching an official broadcast channel for daily SSB news, current affairs, or test alerts.
    - Creating a one-way announcement feed for students.

    ARGUMENTS:
    - title (str, required): Channel name / title.
    - about (str, optional): Description / bio of the channel.
    - is_megagroup (bool, optional): Set to True to create a supergroup instead of a broadcast channel (default: False).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True.
    - id (int): Channel chat ID.
    - title (str): Channel title.
    - is_channel (bool): True if broadcast channel.
    - invite_link (str): Exported invite link.
    """
    return await _create_channel(title, about, is_megagroup, account=account)


@mcp.tool()
async def telegram_get_chat_info(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Retrieve comprehensive metadata, participant count, description, and permissions for a chat, group, or channel.

    WHEN TO USE:
    - Checking if a channel exists, its exact participant count, and whether the logged-in account has admin rights.
    - Verifying if forum mode is enabled on a supergroup.
    - Inspecting chat title, username, and description before posting.

    ARGUMENTS:
    - chat_id (str, required): Chat ID (-100...), username (@channel), or user ID.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with id, title, username, participants_count, description/about, is_channel, is_group, is_forum, and admin privileges.
    """
    return await _get_chat_info(chat_id, account)


@mcp.tool()
async def telegram_get_invite_link(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Retrieve or export the primary invite link (t.me/...) for a Telegram group or channel.

    WHEN TO USE:
    - Generating or retrieving an invite link to share with candidates via WhatsApp, email, or SMS.
    - Enrolling newly registered students into the private Telegram preparation community.

    ARGUMENTS:
    - chat_id (str, required): Group or channel ID or username.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with:
    - success (bool): True.
    - invite_link (str): The 'https://t.me/joinchat/...' or 'https://t.me/+...' invite URL.
    """
    return await _get_invite_link(chat_id, account)


@mcp.tool()
async def telegram_manage_participants(
    chat_id: str,
    user_id: str,
    action: str = "add",
    account: str = "default"
) -> Dict[str, Any]:
    """
    Manage group members: add, remove, ban, unban, promote to admin, or demote from admin.

    WHEN TO USE:
    - Enrolling an enrolled candidate into a batch group (action='add').
    - Kicking or banning an disruptive user (action='kick' or 'ban').
    - Promoting a mentor or student leader to admin with moderation rights (action='promote').
    - Demoting an admin back to regular member (action='demote').
    - Unbanning a candidate (action='unban').

    ARGUMENTS:
    - chat_id (str, required): Group or supergroup chat ID.
    - user_id (str, required): Username (@user), numeric user ID, or phone number of the target user.
    - action (str, optional): Action to perform: 'add', 'kick', 'ban', 'unban', 'promote', 'demote' (default: 'add').
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming the moderation action.
    """
    return await _manage_participants(chat_id, user_id, action, account)


@mcp.tool()
async def telegram_ban_and_clean_spammer(
    chat_id: str,
    user_id: str,
    delete_all_messages: bool = True,
    account: str = "default"
) -> Dict[str, Any]:
    """
    1-Click spam defense: Permanently ban a spammer/scammer and purge all messages they sent in the chat.

    WHEN TO USE:
    - Rapidly reacting to spam bots, scammers, or unauthorized promotional links posted in candidate groups.
    - Instantly banning the bad actor and cleaning up the group chat history in a single atomic call.

    ARGUMENTS:
    - chat_id (str, required): Group or supergroup chat ID.
    - user_id (str, required): Spammer username (@username) or numeric user ID.
    - delete_all_messages (bool, optional): If True (default), wipes all messages sent by this user from the chat.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming the ban and message cleanup.
    """
    return await _ban_spammer(chat_id, user_id, delete_all_messages=delete_all_messages, account=account)


@mcp.tool()
async def telegram_set_chat_title(
    chat_id: str,
    title: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Update the official display title of a Telegram group, supergroup, or channel.

    WHEN TO USE:
    - Updating a batch group name (e.g. changing 'SSB Batch 12' to 'SSB Batch 12 - Stage 2 Testing').
    - Adding board countdowns or seasonal tags to community channels.

    ARGUMENTS:
    - chat_id (str, required): Group or channel ID.
    - title (str, required): New title string (up to 128 characters).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming title update.
    """
    return await _set_chat_title(chat_id, title, account)


@mcp.tool()
async def telegram_set_chat_topic(
    chat_id: str,
    topic: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Update the description / 'About' information text of a Telegram group or channel.

    WHEN TO USE:
    - Updating channel bio with new enrollment links, webinar dates, or mentor contact info.
    - Setting rules and guidelines in group descriptions.

    ARGUMENTS:
    - chat_id (str, required): Group or channel ID.
    - topic (str, required): New description / about text (up to 255 characters).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming description update.
    """
    return await _set_chat_topic(chat_id, topic, account)


@mcp.tool()
async def telegram_set_chat_photo(
    chat_id: str,
    photo_path: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Upload and set a new profile avatar / logo photo for a Telegram group or channel.

    WHEN TO USE:
    - Updating group branding with the official SSB Academy logo or batch emblem.
    - Setting seasonal event banners as group avatars.

    ARGUMENTS:
    - chat_id (str, required): Group or channel ID.
    - photo_path (str, required): Filesystem path to the image file (JPG/PNG).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming photo update.
    """
    return await _set_chat_photo(chat_id, photo_path, account)


@mcp.tool()
async def telegram_join_channel(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Join a public or private Telegram channel or supergroup by username, chat ID, or invite link.

    WHEN TO USE:
    - Joining competitor intelligence channels or public SSB defense news channels to ingest updates.
    - Joining candidate discussion groups via an invite link (e.g. 'https://t.me/+...').

    ARGUMENTS:
    - chat_id (str, required): Public channel username (@channel_name), chat ID, or invite link string.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming channel join with chat ID and title.
    """
    return await _join_channel(chat_id, account)


@mcp.tool()
async def telegram_leave_chat(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Leave a Telegram group or channel.

    WHEN TO USE:
    - Exiting completed batch groups or archived channels that are no longer monitored.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or username to leave.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming departure.
    """
    return await _leave_chat(chat_id, account)


@mcp.tool()
async def telegram_mute_chat(
    chat_id: str,
    mute_minutes: Optional[int] = None,
    mute_forever: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Mute push notifications for a Telegram chat, group, or channel.

    WHEN TO USE:
    - Suppressing noisy notification alerts from large discussion groups during off-hours or live webinars.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or username.
    - mute_minutes (int, optional): Duration in minutes to mute (e.g. 60 for 1 hour, 480 for 8 hours).
    - mute_forever (bool, optional): If True, mutes notifications indefinitely.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming notifications are muted.
    """
    return await _mute_chat(chat_id, mute_minutes, mute_forever, account)


@mcp.tool()
async def telegram_unmute_chat(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Unmute push notifications for a previously muted Telegram chat or channel.

    WHEN TO USE:
    - Restoring regular notification alerts for high-priority candidate groups.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or username.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming notifications are restored.
    """
    return await _unmute_chat(chat_id, account)


# =========================================================================
# 5. CONTACTS, USER PROFILES & PRIVACY TOOLS
# =========================================================================

@mcp.tool()
async def telegram_search_contacts(
    query: str = "",
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Search saved Telegram contacts by first name, last name, username, or phone number.

    WHEN TO USE:
    - Finding a candidate's Telegram user entity by their name or phone number.
    - Checking if a newly enrolled student is already in the contact list.

    ARGUMENTS:
    - query (str, optional): Search keyword (name, username, or phone number).
    - limit (int, optional): Max contacts to return (default: 20).
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with matching contact objects containing id, first_name, last_name, username, and phone.
    """
    return await _search_contacts(query, limit=limit, account=account)


@mcp.tool()
async def telegram_get_me(
    account: str = "default"
) -> Dict[str, Any]:
    """
    Retrieve profile details, phone number, and username of the currently logged-in Telegram user.

    WHEN TO USE:
    - Verifying connection identity and health of the active account (e.g. Reena's account).
    - Inspecting logged-in user ID, username, and phone number.

    ARGUMENTS:
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with id, username, first_name, last_name, phone, and is_bot status.
    """
    return await _get_me(account)


@mcp.tool()
async def telegram_get_user_profile(
    user_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Inspect the public profile, bio, username, and online status of any Telegram user.

    WHEN TO USE:
    - Checking a candidate's Telegram profile information, bio, and verified username.
    - Validating user identity before granting group access.

    ARGUMENTS:
    - user_id (str, required): Username (@user), numeric user ID, or phone number.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary with user ID, name, username, bio, and profile status.
    """
    return await _get_user_profile(user_id, account)


@mcp.tool()
async def telegram_block_user(
    user_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Block a Telegram user to prevent them from sending private messages or calls.

    WHEN TO USE:
    - Protecting the account from abusive individuals, harassment, or persistent spam bots.

    ARGUMENTS:
    - user_id (str, required): Username (@user), numeric user ID, or phone number.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming user was blocked.
    """
    return await _block_user(user_id, account)


@mcp.tool()
async def telegram_unblock_user(
    user_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Unblock a previously blocked Telegram user.

    WHEN TO USE:
    - Restoring messaging access for a candidate after resolving an administrative hold.

    ARGUMENTS:
    - user_id (str, required): Username (@user), numeric user ID, or phone number.
    - account (str, optional): Telegram account identifier (default: 'default').

    RETURNS:
    JSON dictionary confirming user was unblocked.
    """
    return await _unblock_user(user_id, account)


# =========================================================================
# 6. OFFICIAL BOT & BROADCAST TOOLS
# =========================================================================

@mcp.tool()
async def telegram_bot_send_post(
    channel_username: str,
    text: str,
    buttons: Optional[List[Dict[str, str]]] = None
) -> Dict[str, Any]:
    """
    Broadcast an official interactive HTML announcement with clickable inline URL buttons via Telegram Bot API.

    WHEN TO USE:
    - Publishing official channel broadcasts with branded call-to-action buttons (e.g. 'Register for Mock SSB', 'Download PDF', 'Join Live Webinar').
    - Official announcements where Bot API formatting and rich buttons are preferred over user accounts.

    ARGUMENTS:
    - channel_username (str, required): Channel username (@my_channel) or channel ID (-100...).
    - text (str, required): Formatted post text (HTML supported).
    - buttons (list of dict, optional): List of inline button dicts with 'text' and 'url' (e.g. [{"text": "Start Practice", "url": "https://ssbprep.com"}]).

    RETURNS:
    JSON dictionary confirming broadcast with message ID.
    """
    return await _bot_send_post(channel_username, text, buttons=buttons)


@mcp.tool()
async def telegram_bot_send_document(
    channel_username: str,
    document_path: str,
    caption: str = "",
    topic_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Send an official document or PDF publication to a channel or forum topic via Bot API.

    WHEN TO USE:
    - Publishing official newsletters, monthly current affairs digests, or test schedules as bot documents.

    ARGUMENTS:
    - channel_username (str, required): Channel username or ID.
    - document_path (str, required): Filesystem path to document/PDF.
    - caption (str, optional): Accompanying text caption.
    - topic_id (int, optional): Forum topic thread ID.

    RETURNS:
    JSON dictionary confirming document dispatch.
    """
    return await _bot_send_document(channel_username, document_path, caption=caption, topic_id=topic_id)


# =========================================================================
# 7. SYSTEM STATUS & DATA RETENTION
# =========================================================================

@mcp.tool()
async def telegram_get_status(account: str = "default") -> Dict[str, Any]:
    """
    Inspect connection health and operational status for Telegram MTProto accounts, Bot API, and Groq Whisper pool.

    WHEN TO USE:
    - Diagnostic health check: verifying session auth, API rate limit status, and transcription worker readiness.

    ARGUMENTS:
    - account (str, optional): Account identifier (default: 'default').

    RETURNS:
    JSON dictionary with MTProto accounts health, Bot API readiness, and Groq Whisper pool key metrics.
    """
    accounts = await _get_accounts_status(account)
    pool = await _get_transcriber_pool_status()
    return {
        "success": True,
        "accounts": accounts,
        "speech_to_text_pool": pool
    }


@mcp.tool()
async def telegram_cleanup_messages(days: Optional[int] = 30) -> Dict[str, Any]:
    """
    Purge locally cached Telegram messages older than specified days to free disk space.

    WHEN TO USE:
    - Routine maintenance: cleaning up local SQLite message cache older than 30 or 60 days.

    ARGUMENTS:
    - days (int, optional): Retention period in days (default: 30 days).

    RETURNS:
    JSON dictionary reporting number of purged messages and freed space.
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


# =========================================================================
# 8. CONSOLIDATED ACTION ROUTERS (BACKWARD COMPATIBILITY)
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
    topic_id: Optional[int] = None,
    drop_author: bool = False,
    silent: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Consolidated action router for existing Telegram messages. Supports download, edit, delete, react, pin, unpin, forward, and mark_read.

    WHEN TO USE:
    - Performing any post-send message action through a single unified tool.

    ACTIONS:
    - 'download': Download media attachment (photo, PPDT image, PDF, voice note) to disk (requires message_id).
    - 'edit': Edit text of a previously sent message (requires message_id, text).
    - 'delete': Delete messages for everyone (requires message_id or message_ids).
    - 'react': Add or clear emoji reaction (requires message_id, reaction).
    - 'pin': Pin message in group/channel (requires message_id).
    - 'unpin': Unpin message or clear all pins (set unpin_all=True).
    - 'forward': Forward messages to another chat (requires message_ids, to_chat).
    - 'mark_read': Mark messages read up to max_id.

    ARGUMENTS:
    - chat_id (str, required): Chat ID or username.
    - action (str, required): 'download', 'edit', 'delete', 'react', 'pin', 'unpin', 'forward', 'mark_read'.
    - message_id (int, optional): Target message ID.
    - message_ids (list of int, optional): Multiple message IDs for bulk delete or forward.
    - text (str, optional): New text for edit action.
    - reaction (str, optional): Emoji for reaction.
    - to_chat (str, optional): Destination chat for forward.
    - output_dir (str, optional): Target directory for downloaded media.
    - account (str, optional): Account identifier (default: 'default').

    RETURNS:
    JSON dictionary with action results.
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
        return await _forward_msg(chat_id, mids, to_chat, topic_id=topic_id, drop_author=drop_author, silent=silent, account=account)
    elif action == "mark_read":
        return await _mark_read(chat_id, max_id, account)
    elif action == "download":
        if message_id is None:
            return {"success": False, "error": "message_id required for download"}
        return await _download_media(chat_id, message_id, output_dir, account)
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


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
    """
    Consolidated administration tool for groups, broadcast channels, forum topics, and polls.

    WHEN TO USE:
    - Managing chats, moderation, topics, and polls through a single consolidated action router.

    ACTIONS:
    - 'get_info': Inspect chat metadata, participant count, and permissions (requires chat_id).
    - 'create': Create group or broadcast channel (requires title, users, is_channel).
    - 'update': Update chat title, description/about, or avatar photo (requires chat_id).
    - 'get_invite_link': Retrieve/export public invite link (requires chat_id).
    - 'join': Join public or private channel by username or link.
    - 'leave': Leave a group or channel (requires chat_id).
    - 'add_users': Add members to group (requires chat_id, users).
    - 'kick' / 'ban' / 'unban' / 'promote' / 'demote': Member moderation (requires chat_id, user_id).
    - 'ban_spammer': 1-click ban spammer and wipe their recent messages (requires chat_id, user_id).
    - 'create_topic': Create forum topic thread in supergroup (requires chat_id, title).
    - 'edit_topic': Rename or close/reopen forum topic (requires chat_id, topic_id).
    - 'list_topics': List forum topic threads in supergroup (requires chat_id).
    - 'create_poll': Create native interactive poll or quiz (requires chat_id, poll_question, poll_options).

    ARGUMENTS:
    - action (str, required): One of the actions above.
    - chat_id (str, optional): Target chat ID or username.
    - title (str, optional): Group, channel, or topic title.
    - topic / about (str, optional): Description text.
    - photo_path (str, optional): Avatar image path.
    - is_channel (bool, optional): True for broadcast channel.
    - user_id (str, optional): Moderation target user.
    - users (list of str, optional): Users to add or invite.
    - topic_id (int, optional): Forum topic thread ID.
    - poll_question (str, optional): Poll question.
    - poll_options (list of str, optional): Poll options.
    - is_quiz (bool, optional): True for graded quiz.
    - correct_option_id (int, optional): Correct quiz answer index.
    - closed (bool, optional): Lock/unlock topic thread.
    - account (str, optional): Account identifier (default: 'default').

    RETURNS:
    JSON dictionary with results of the chat management action.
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


@mcp.tool()
async def telegram_user_settings(
    user_id: Optional[str] = None,
    action: str = "get_profile",
    query: Optional[str] = None,
    mute_minutes: Optional[int] = None,
    mute_forever: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Consolidated user profile inspection, contact search, privacy blocking, and notification muting tool.

    WHEN TO USE:
    - Managing user interactions, viewing profiles, or modifying chat mute settings through a single router.

    ACTIONS:
    - 'get_profile': Retrieve user profile and bio (requires user_id).
    - 'get_me': Inspect active logged-in Telegram account.
    - 'search_contacts': Search saved contacts by name or phone number (requires query).
    - 'block': Block user (requires user_id).
    - 'unblock': Unblock user (requires user_id).
    - 'mute': Mute chat notifications (requires user_id or query).
    - 'unmute': Restore chat notifications (requires user_id or query).

    ARGUMENTS:
    - user_id (str, optional): Target user ID or username.
    - action (str, optional): Action name (default: 'get_profile').
    - query (str, optional): Search query for contacts.
    - mute_minutes (int, optional): Minutes to mute.
    - mute_forever (bool, optional): True to mute permanently.
    - account (str, optional): Account identifier (default: 'default').

    RETURNS:
    JSON dictionary with action results.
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
# 5. TELEGRAM BOT API & AUTONOMOUS BOT INTERACTION TOOLS
# =========================================================================

@mcp.tool()
async def telegram_bot_send_post(
    chat_id: str,
    text: str,
    buttons: Optional[List[Dict[str, str]]] = None,
    parse_mode: str = "HTML",
    topic_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Broadcast an official interactive HTML post with optional inline URL buttons via Telegram Bot API (e.g. @SSBCoreAI_Defence_bot).

    WHEN TO USE:
    - Publishing official channel broadcasts with branded call-to-action buttons (e.g. 'Register for Mock SSB', 'Download PDF', 'Join Live Webinar').
    - Official announcements where Bot API formatting and rich buttons are preferred over user accounts.

    ARGUMENTS:
    - chat_id (str, required): Channel username (@my_channel), group ID (-100...), or user ID.
    - text (str, required): Formatted post text (HTML supported).
    - buttons (list of dict, optional): List of inline button dicts with 'text' and 'url' (e.g. [{"text": "Start Practice", "url": "https://ssbprep.com"}]).
    - parse_mode (str, optional): 'HTML' (default) or 'MarkdownV2'.
    - topic_id (int, optional): Forum topic thread ID.

    RETURNS:
    JSON dictionary confirming broadcast with message ID.
    """
    return await _bot_send_post(chat_id=chat_id, text=text, buttons=buttons, parse_mode=parse_mode, topic_id=topic_id)


@mcp.tool()
async def telegram_bot_send_document(
    chat_id: str,
    file_path: str,
    caption: Optional[str] = None,
    topic_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Broadcast a PDF, document, study material, or media file to a channel/group via Telegram Bot API.

    WHEN TO USE:
    - Sending official SSB study PDFs, test question papers, current affairs magazines via Bot API.

    ARGUMENTS:
    - chat_id (str, required): Target chat username (@channel), group ID, or user ID.
    - file_path (str, required): Absolute or relative path to local document or PDF.
    - caption (str, optional): Optional caption text.
    - topic_id (int, optional): Forum topic thread ID.

    RETURNS:
    JSON dictionary confirming document broadcast.
    """
    return await _bot_send_document(chat_id=chat_id, file_path=file_path, caption=caption, topic_id=topic_id)


@mcp.tool()
async def telegram_bot_pin_message(
    chat_id: str,
    message_id: int,
    disable_notification: bool = False
) -> Dict[str, Any]:
    """
    Pin a message in a channel or group using Telegram Bot API.

    WHEN TO USE:
    - Pinning official bot announcements, rules, or alerts at the top of a channel or group.

    ARGUMENTS:
    - chat_id (str, required): Channel or group ID.
    - message_id (int, required): Numeric ID of message to pin.
    - disable_notification (bool, optional): If True, pins silently without notifying all members.

    RETURNS:
    JSON dictionary confirming pin action.
    """
    return await _bot_pin_msg(chat_id=chat_id, message_id=message_id, disable_notification=disable_notification)


@mcp.tool()
async def telegram_interact_with_bot(
    bot_username: str,
    command: str,
    args: Optional[str] = None,
    wait_for_reply: bool = True,
    timeout_seconds: float = 8.0,
    account: str = "default"
) -> Dict[str, Any]:
    """
    Autonomously interact with ANY Telegram Bot (e.g. @BotFather, @pehlakadam_bot, quiz bots, AI bots).
    Sends commands (/start, /help, /newbot, etc.), queries, or messages, and captures the bot's direct reply text and inline buttons.

    WHEN TO USE:
    - Interacting with external Telegram bots: automating quiz bots, query bots, or admin bots.
    - Sending /start commands or testing bot workflows.
    - Retrieving dynamic responses or options from other Telegram bots.

    ARGUMENTS:
    - bot_username (str, required): Bot username (e.g. '@BotFather' or 'pehlakadam_bot').
    - command (str, required): Command to execute (e.g. '/start', '/help', 'status').
    - args (str, optional): Arguments to pass to the bot command.
    - wait_for_reply (bool, optional): If True (default), waits for the bot's reply and returns its text and buttons.
    - timeout_seconds (float, optional): Maximum seconds to wait for bot response (default 8.0s).
    - account (str, optional): Account to send from (default: 'default').

    RETURNS:
    JSON dictionary with sent message info and bot's reply text and inline buttons.
    """
    return await _interact_with_bot(
        bot_username=bot_username,
        command=command,
        args=args,
        wait_for_reply=wait_for_reply,
        timeout_seconds=timeout_seconds,
        account=account
    )


@mcp.tool()
async def telegram_get_status(
    account: str = "default"
) -> Dict[str, Any]:
    """
    Inspect connection health and operational readiness for Telegram MTProto accounts, official Bot API, and Groq Whisper transcription pool.

    WHEN TO USE:
    - Health diagnostics: verifying account auth, Bot API configuration, and transcription worker readiness.

    ARGUMENTS:
    - account (str, optional): Account identifier (default: 'default').

    RETURNS:
    JSON dictionary with MTProto accounts health, Bot API readiness, and Groq Whisper pool key metrics.
    """
    res = await _get_accounts_status(account=account)
    if _get_transcriber_pool_status:
        try:
            res["groq_whisper_pool"] = _get_transcriber_pool_status()
        except Exception:
            pass
    return res


# =========================================================================
# HIGH-EFFICIENCY MEDIA BUNDLE & SERVER-SIDE TRANSFER TOOLS
# =========================================================================

@mcp.tool()
async def telegram_get_media_bundle(
    file_paths: Optional[List[str]] = None,
    folder: Optional[str] = None,
    manifest_metadata: Optional[List[Dict[str, Any]]] = None,
    target_chat: Optional[str] = "Pehlakadamssb",
    limit: int = 200,
) -> Dict[str, Any]:
    """
    Package server-side media files (PPDT/TAT photos, debriefs, PDFs) into a single ZIP bundle with manifest.json.
    Enables pulling all media through Cloudflare Tunnel in one shot (~28MB) instead of 40 separate calls.
    Manifest maps each file to message_id, board, date, caption, and file size.
    """
    import zipfile
    import re
    import json
    from datetime import datetime, timezone

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    resolved_files = []
    if file_paths:
        for fp in file_paths:
            full_p = fp if os.path.isabs(fp) else os.path.join(base_dir, fp)
            if os.path.exists(full_p) and os.path.isfile(full_p):
                resolved_files.append(full_p)
    else:
        target_folder = folder or os.path.join("extracted_media", target_chat or "Pehlakadamssb")
        full_dir = target_folder if os.path.isabs(target_folder) else os.path.join(base_dir, target_folder)
        if os.path.exists(full_dir) and os.path.isdir(full_dir):
            for fname in sorted(os.listdir(full_dir)):
                if fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".pdf", ".mp4", ".ogg")):
                    resolved_files.append(os.path.join(full_dir, fname))
                    if len(resolved_files) >= limit:
                        break

    if not resolved_files:
        return {"status": "error", "error": "No media files found for bundling."}

    meta_by_name = {}
    meta_by_id = {}
    if manifest_metadata:
        for item in manifest_metadata:
            if isinstance(item, dict):
                fn = item.get("file_name") or item.get("filename")
                mid = item.get("message_id") or item.get("id")
                if fn:
                    meta_by_name[fn] = item
                if mid:
                    meta_by_id[str(mid)] = item

    manifest_items = []
    total_bytes = 0
    for fpath in resolved_files:
        fname = os.path.basename(fpath)
        fsize = os.path.getsize(fpath)
        total_bytes += fsize

        mid_match = re.search(r'msg_(\d+)', fname)
        msg_id = int(mid_match.group(1)) if mid_match else None
        meta = meta_by_name.get(fname) or (meta_by_id.get(str(msg_id)) if msg_id else {}) or {}

        ext = os.path.splitext(fname)[1].lower()
        mime_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".pdf": "application/pdf",
        }
        mime = mime_map.get(ext, "application/octet-stream")

        manifest_items.append({
            "file_name": fname,
            "message_id": meta.get("message_id") or msg_id,
            "board": meta.get("board", "SSB"),
            "date": meta.get("date"),
            "caption": meta.get("caption", ""),
            "size_bytes": fsize,
            "mime_type": mime,
        })

    manifest_data = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "total_files": len(manifest_items),
        "total_size_bytes": total_bytes,
        "total_size_mb": round(total_bytes / (1024 * 1024), 2),
        "target_chat": target_chat,
        "files": manifest_items,
    }

    bundles_dir = os.path.join(base_dir, "extracted_media", "bundles")
    os.makedirs(bundles_dir, exist_ok=True)
    bundle_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    bundle_filename = f"media_bundle_{target_chat or 'ssb'}_{bundle_id}.zip"
    bundle_path = os.path.join(bundles_dir, bundle_filename)

    with zipfile.ZipFile(bundle_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest_data, indent=2))
        for fpath in resolved_files:
            zf.write(fpath, arcname=os.path.basename(fpath))

    zip_size_bytes = os.path.getsize(bundle_path)
    return {
        "status": "success",
        "bundle_name": bundle_filename,
        "total_files": len(manifest_items),
        "total_size_mb": round(zip_size_bytes / (1024 * 1024), 2),
        "raw_size_mb": manifest_data["total_size_mb"],
        "download_url": f"/api/mcp-connector/media-bundle/download/{bundle_filename}",
        "local_zip_path": bundle_path,
        "manifest_preview": manifest_items[:5],
    }


@mcp.tool()
async def telegram_get_media_file(
    file_path: str,
) -> Dict[str, Any]:
    """Retrieve a single server-side media file as base64 for one-off lookups."""
    import base64
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    full_p = file_path if os.path.isabs(file_path) else os.path.join(base_dir, file_path)

    if not os.path.exists(full_p) or not os.path.isfile(full_p):
        return {"status": "error", "error": f"File '{file_path}' not found on server."}

    ext = os.path.splitext(full_p)[1].lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".pdf": "application/pdf",
    }
    mime = mime_map.get(ext, "application/octet-stream")
    size = os.path.getsize(full_p)

    with open(full_p, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")

    return {
        "status": "success",
        "file_name": os.path.basename(full_p),
        "file_path": full_p,
        "size_bytes": size,
        "size_kb": round(size / 1024, 1),
        "mime_type": mime,
        "base64_data": b64,
    }


@mcp.tool()
async def telegram_extract_pdf_text(
    file_path: str,
    max_pages: int = 50,
) -> Dict[str, Any]:
    """Extract structured text, pages, and metadata from large PDF booklets."""
    import pypdf
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    full_p = file_path if os.path.isabs(file_path) else os.path.join(base_dir, file_path)

    if not os.path.exists(full_p):
        return {"status": "error", "error": f"PDF '{file_path}' not found on server."}

    try:
        reader = pypdf.PdfReader(full_p)
        total_pages = len(reader.pages)
        pages_to_read = min(total_pages, max_pages)

        extracted_pages = []
        full_text_chunks = []
        for i in range(pages_to_read):
            page_text = reader.pages[i].extract_text() or ""
            extracted_pages.append({"page": i + 1, "text_length": len(page_text), "preview": page_text[:200]})
            full_text_chunks.append(f"--- Page {i + 1} ---\n{page_text}")

        meta = {}
        if reader.metadata:
            meta = {
                "title": getattr(reader.metadata, "title", None),
                "author": getattr(reader.metadata, "author", None),
                "subject": getattr(reader.metadata, "subject", None),
            }

        return {
            "status": "success",
            "file_name": os.path.basename(full_p),
            "total_pages": total_pages,
            "pages_read": pages_to_read,
            "metadata": meta,
            "extracted_text": "\n\n".join(full_text_chunks),
            "page_summaries": extracted_pages,
        }
    except Exception as e:
        return {"status": "error", "error": f"PDF extraction failed: {str(e)}"}


@mcp.tool()
async def telegram_upload_media_file(
    file_name: str,
    base64_data: str,
    target_folder: str = "extracted_media/recreations",
) -> Dict[str, Any]:
    """Upload a recreation, cleaned-up SSB image, or PDF from local workspace to server storage."""
    import base64
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    full_dir = target_folder if os.path.isabs(target_folder) else os.path.join(base_dir, target_folder)
    os.makedirs(full_dir, exist_ok=True)

    clean_name = os.path.basename(file_name)
    save_path = os.path.join(full_dir, clean_name)

    try:
        raw_bytes = base64.b64decode(base64_data)
        with open(save_path, "wb") as f:
            f.write(raw_bytes)

        return {
            "status": "success",
            "file_name": clean_name,
            "saved_path": save_path,
            "size_bytes": len(raw_bytes),
            "size_kb": round(len(raw_bytes) / 1024, 1),
        }
    except Exception as e:
        return {"status": "error", "error": f"Upload failed: {str(e)}"}


@mcp.tool()
async def telegram_send_server_file(
    target: str,
    file_path: Optional[str] = None,
    message_id_to_forward: Optional[int] = None,
    from_chat: Optional[str] = None,
    caption: str = "",
    topic_id: Optional[int] = None,
    account: str = "default",
) -> Dict[str, Any]:
    """
    Send or forward a photo/file directly on Telegram servers without downloading to local disk.
    If message_id_to_forward is provided, streams the media handle directly between Telegram chats.
    """
    import telegram_client
    client = await telegram_client.get_client(account)
    target_entity = await telegram_client.resolve_entity(client, target)

    kwargs = {}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)

    try:
        if message_id_to_forward:
            src_entity = target_entity
            if from_chat:
                src_entity = await telegram_client.resolve_entity(client, from_chat)
            msg = await client.get_messages(src_entity, ids=int(message_id_to_forward))
            if not msg or not msg.media:
                return {"status": "error", "error": f"Message {message_id_to_forward} has no media."}
            sent_msg = await client.send_file(target_entity, msg.media, caption=caption or msg.text or "", **kwargs)
            return {
                "success": True,
                "sent_directly_on_server": True,
                "message_id": sent_msg.id,
                "target": target,
                "caption": caption or msg.text or "",
            }

        if not file_path:
            return {"status": "error", "error": "file_path or message_id_to_forward required"}

        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        full_p = file_path if os.path.isabs(file_path) else os.path.join(base_dir, file_path)
        if not os.path.exists(full_p):
            return {"status": "error", "error": f"File '{file_path}' not found."}

        sent_msg = await client.send_file(target_entity, full_p, caption=caption, **kwargs)
        return {
            "success": True,
            "message_id": sent_msg.id,
            "target": target,
            "file_name": os.path.basename(full_p),
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    mcp.run()


