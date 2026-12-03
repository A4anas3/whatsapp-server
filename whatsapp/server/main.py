import os
from typing import List, Dict, Any, Optional, Union
try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("whatsapp")
except (ImportError, ModuleNotFoundError):
    from mcp.server.mcpserver import MCPServer
    mcp = MCPServer("whatsapp")

from whatsapp import (
    search_contacts as _wa_search_contacts,
    list_messages as _wa_list_messages,
    list_chats as _wa_list_chats,
    get_chat as _wa_get_chat,
    get_direct_chat_by_contact as _wa_get_direct_chat_by_contact,
    get_last_interaction as _wa_get_last_interaction,
    send_message as _wa_send_message,
    send_file as _wa_send_file,
    send_audio_message as _wa_audio_voice_message,
    download_media as _wa_download_media,
    mark_as_read as _wa_mark_as_read,
    get_group_info as _wa_get_group_info,
    create_group as _wa_create_group,
    get_group_invite_link as _wa_get_group_invite_link,
    set_group_name as _wa_set_group_name,
    set_group_topic as _wa_set_group_topic,
    set_group_photo as _wa_set_group_photo,
    link_group_to_community as _wa_link_group_to_community,
    unlink_group_from_community as _wa_unlink_group_from_community,
    list_community_subgroups as _wa_list_community_subgroups,
    update_group_participants as _wa_update_group_participants,
    extract_group_contacts as _wa_extract_group_contacts,
    delete_message as _wa_delete_message,
    forward_message as _wa_forward_message,
    block_contact as _wa_block_contact,
    ban_and_clean_spammer as _wa_ban_and_clean_spammer,
    react_to_message as _wa_react_to_message,
    set_presence as _wa_set_presence,
    list_channels as _wa_list_channels,
    post_status as _wa_post_status,
    send_bulk_messages as _wa_send_bulk_messages,
    get_auth_status as _wa_get_auth_status,
    set_webhook_url as _wa_set_webhook_url,
    transcribe_voice as _wa_transcribe_voice,
    get_transcriber_pool_status as _wa_get_transcriber_pool_status,
)


# =========================================================================
# 1. CORE MESSAGING & MEDIA TOOLS
# =========================================================================

@mcp.tool()
def whatsapp_send_message(
    recipient: Optional[Any] = None,
    target: Optional[Any] = None,
    message: str = "",
    text: Optional[str] = None,
    media_path: Optional[str] = None,
    media_url: Optional[str] = None,
    is_voice_note: bool = False,
    typing_delay: int = 0,
    delay_seconds: float = 2.0
) -> Dict[str, Any]:
    """
    Unified WhatsApp messaging tool: send text, local media files with captions, native voice notes, status stories, or bulk broadcasts.

    WHEN TO USE:
    - Messaging contacts directly on WhatsApp using their phone number or JID.
    - Sending announcements, files, or reminders to WhatsApp groups (`@g.us`) or owned channels (`@newsletter`).
    - Posting WhatsApp Status stories (set recipient='status' or 'story').
    - Sending a message or file to multiple recipients sequentially with a delay.

    ARGUMENTS:
    - recipient (str or list, optional): Phone number ('919876543210'), user JID ('919876543210@s.whatsapp.net'), group JID ('123...@g.us'), channel JID ('123...@newsletter'), 'status'/'story' for WhatsApp Status, or a list / comma-separated string of recipients for bulk sending. Either `recipient` or `target` must be provided.
    - target (str or list, optional): Alias for `recipient` used when `recipient` is omitted.
    - message (str, optional): Text message body or media caption (default: "").
    - text (str, optional): Alias for `message` used when `message` is empty.
    - media_path (str, optional): Local filesystem path to an image, PDF, audio, or video file to attach.
    - media_url (str, optional): Alias for `media_path` (must also be a local filesystem path accessible to the server; remote HTTP URLs are not fetched).
    - is_voice_note (bool, optional): When True and a local audio file is provided for a single recipient, converts to OGG Opus (via ffmpeg if needed) and sends as a push-to-talk voice note (default: False).
    - typing_delay (int, optional): Seconds of simulated 'typing...' presence before sending a single text-only message (default: 0; ignored for media, voice notes, status, and bulk).
    - delay_seconds (float, optional): Seconds to sleep between recipients during bulk sends (default: 2.0).

    RETURNS:
    Dictionary with `success` (bool) and `message` (str) for single sends; adds `target: "status"` for status posts; or returns bulk summary (`success`, `total`, `sent`, `failed`, `dispatches`, `errors`) when multiple recipients are provided.
    """
    dest = recipient if recipient is not None else target
    if dest is None:
        return {"success": False, "error": "recipient or target required"}

    msg_body = message if message else (text or "")
    media_file = media_path or media_url

    target_str = str(dest).strip()
    if target_str.lower() in ["status", "story"]:
        ok, msg = _wa_post_status(msg_body, media_file)
        return {"success": ok, "message": msg, "target": "status"}

    if isinstance(dest, list) or (isinstance(dest, str) and "," in dest):
        targets = dest if isinstance(dest, list) else [t.strip() for t in dest.split(",") if t.strip()]
        return _wa_send_bulk_messages(targets, msg_body, delay_seconds, media_file)

    if is_voice_note and media_file:
        ok, msg = _wa_audio_voice_message(target_str, media_file)
        return {"success": ok, "message": msg}
    if media_file:
        ok, msg = _wa_send_file(target_str, media_file, caption=msg_body)
        return {"success": ok, "message": msg}
    ok, msg = _wa_send_message(target_str, msg_body, typing_delay)
    return {"success": ok, "message": msg}


@mcp.tool()
def whatsapp_send_file(
    recipient: str,
    file_path: str,
    caption: str = ""
) -> Dict[str, Any]:
    """
    Send a local document, image, PDF, audio, or video file to a WhatsApp chat, group, or channel.

    WHEN TO USE:
    - Sharing PDFs, images, audio, video, or documents from the local filesystem to a WhatsApp recipient.
    - Uploading images or documents into groups or owned channels.

    ARGUMENTS:
    - recipient (str, required): Target phone number ('919876543210'), user JID ('...@s.whatsapp.net'), group JID ('...@g.us'), or channel JID ('...@newsletter').
    - file_path (str, required): Local filesystem path to the file to upload and send.
    - caption (str, optional): Text caption accompanying the file (default: "").

    RETURNS:
    Dictionary with `success` (bool) and `message` (str) confirming dispatch or describing the error.
    """
    ok, msg = _wa_send_file(recipient, file_path, caption=caption)
    return {"success": ok, "message": msg}


@mcp.tool()
def whatsapp_download_media(
    message_id: str,
    chat_jid: str
) -> Dict[str, Any]:
    """
    Download a photo, video, voice note, audio, or document attachment from a stored WhatsApp message to disk on the bridge host.

    WHEN TO USE:
    - Saving received images, videos, voice notes, or documents for inspection or processing.
    - Retrieving audio files before transcription.

    ARGUMENTS:
    - message_id (str, required): WhatsApp message ID containing the media (as shown by `whatsapp_list_messages`).
    - chat_jid (str, required): Chat JID (e.g. '919876543210@s.whatsapp.net', '120363...@g.us', or '120363...@newsletter') where the message was received.

    RETURNS:
    Dictionary with `success` (bool), `file_path` (str or None: absolute path on the bridge host if downloaded), `message_id` (str), and `chat_jid` (str).
    """
    path = _wa_download_media(message_id, chat_jid)
    return {
        "success": bool(path),
        "file_path": path,
        "message_id": message_id,
        "chat_jid": chat_jid
    }


@mcp.tool()
def whatsapp_delete_message(
    chat_jid: str,
    message_id: str,
    sender_jid: Optional[str] = None
) -> Dict[str, Any]:
    """
    Revoke / delete a WhatsApp message for everyone in a chat or group.

    WHEN TO USE:
    - Moderating groups: deleting spam, offensive messages, or unauthorized links (requires group admin for other users' messages).
    - Retracting your own previously sent messages.

    ARGUMENTS:
    - chat_jid (str, required): Chat or group JID where the message is located.
    - message_id (str, required): ID of the message to revoke.
    - sender_jid (str, optional): Sender JID when deleting another participant's message in a group as an admin.

    RETURNS:
    Dictionary with `success` (bool), `chat_jid` (str), `message_id` (str), and `timestamp` on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_delete_message(chat_jid, message_id, sender_jid)


@mcp.tool()
def whatsapp_forward_message(
    source_chat_jid: str,
    message_id: str,
    target_jid: str
) -> Dict[str, Any]:
    """
    Manually forward a stored WhatsApp message (text or media) from any chat to any other chat, group, or channel with WhatsApp's "Forwarded" label.

    Manual forward only: the user decides each forward explicitly — nothing is ever forwarded automatically.
    The source message must already exist in the bridge's local SQLite message store (visible via `whatsapp_list_messages`).

    WHEN TO USE:
    - Forwarding a WhatsApp Channel (`@newsletter`) post into a WhatsApp group (`@g.us`) when requested by the user.
    - Forwarding a stored text or media message from any source chat (channel, group, or DM) to any target (group, DM, or channel).

    ARGUMENTS:
    - source_chat_jid (str, required): JID of the source chat holding the stored message (e.g. '120363000000000000@newsletter' for a channel, '123...@g.us' for a group, or '919876543210@s.whatsapp.net' for a DM).
    - message_id (str, required): ID of the stored message to forward, as returned by `whatsapp_list_messages`.
    - target_jid (str, required): Destination chat JID or phone number (e.g. '120363000000000000@g.us' for a group, '919876543210' or '919876543210@s.whatsapp.net' for a DM, or '123...@newsletter' for a channel).

    RETURNS:
    Dictionary with `success` (bool) and `message` (str) on success, or `success: False` and `error` (str) if the message is not in the store or dispatch fails.
    """
    if not source_chat_jid or not message_id or not target_jid:
        return {"success": False, "error": "source_chat_jid, message_id and target_jid are required"}
    return _wa_forward_message(source_chat_jid, message_id, target_jid)


@mcp.tool()
def whatsapp_react_to_message(
    chat_jid: str,
    message_id: str,
    emoji: str = "👍"
) -> Dict[str, Any]:
    """
    Add or remove an emoji reaction on a WhatsApp message in a DM, group, or channel.

    WHEN TO USE:
    - Acknowledging messages with an emoji reaction (e.g. '👍', '❤️', '🔥', '👏', '✅').
    - Removing a previously sent reaction by passing `emoji=""`.

    ARGUMENTS:
    - chat_jid (str, required): Chat, group, or channel JID (`@s.whatsapp.net`, `@g.us`, or `@newsletter`).
    - message_id (str, required): Message ID (for `@newsletter` channels, must be the integer server ID string).
    - emoji (str, optional): Emoji character to react with (default: '👍'). Pass "" to remove reaction.

    RETURNS:
    Dictionary with `success` (bool) and `message` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_react_to_message(chat_jid, message_id, emoji)


@mcp.tool()
def whatsapp_mark_as_read(
    chat_jid: str,
    message_id: str,
    sender_jid: Optional[str] = None
) -> Dict[str, Any]:
    """
    Mark a WhatsApp message as read, sending read receipts (double blue ticks).

    WHEN TO USE:
    - Marking incoming messages as read after reading or processing them.

    ARGUMENTS:
    - chat_jid (str, required): Chat or group JID.
    - message_id (str, required): ID of the message to mark as read.
    - sender_jid (str, optional): Sender JID (helpful for group messages; auto-looked up from store if omitted).

    RETURNS:
    Tuple of `(success: bool, message: str)` confirming read receipt dispatch or describing an error.
    """
    return _wa_mark_as_read(chat_jid, message_id, sender_jid)


@mcp.tool()
def whatsapp_set_presence(
    chat_jid: str,
    is_typing: bool = True,
    is_recording: bool = False
) -> Dict[str, Any]:
    """
    Broadcast live 'typing...', 'recording audio...', or 'paused' chat presence in a WhatsApp chat.

    WHEN TO USE:
    - Simulating natural typing before sending a text reply (`is_typing=True`).
    - Showing audio recording presence before sending a voice note (`is_recording=True`).
    - Clearing typing/recording state (`is_typing=False, is_recording=False` -> sends `'paused'`).

    ARGUMENTS:
    - chat_jid (str, required): Target user or group JID (`@s.whatsapp.net` or `@g.us`).
    - is_typing (bool, optional): Broadcast typing indicator (default: True). Ignored if `is_recording=True`.
    - is_recording (bool, optional): Broadcast audio recording indicator (default: False).

    RETURNS:
    Dictionary with `success` (bool), `chat_jid` (str), and `state` (str: `'typing'`, `'recording'`, or `'paused'`) on success, or `error` (str) on failure.
    """
    return _wa_set_presence(chat_jid, is_typing, is_recording)


@mcp.tool()
def whatsapp_post_status(
    caption: str = "",
    media_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Publish a WhatsApp Status story (text or local media file) to `status@broadcast`.

    WHEN TO USE:
    - Posting text updates, announcements, images, or videos to your WhatsApp Status story.

    ARGUMENTS:
    - caption (str, optional): Text status content or media caption (default: "").
    - media_path (str, optional): Local filesystem path to a photo, video, or media file; if omitted or not found locally, posts text-only status.

    RETURNS:
    Dictionary with `success` (bool) and `message` (str) confirming story publication or describing an error.
    """
    ok, msg = _wa_post_status(caption, media_path)
    return {"success": ok, "message": msg}


@mcp.tool()
def whatsapp_transcribe_voice(
    message_id: str,
    chat_jid: str
) -> Dict[str, Any]:
    """
    Download a WhatsApp audio/voice note message and transcribe it into text using the Groq Whisper key pool.

    WHEN TO USE:
    - Converting received voice messages or audio attachments into text.
    - Downloading and transcribing spoken queries (falls back to returning the downloaded `audio_file` path with `provider='download_only'` if no Groq key is configured or transcription fails).

    ARGUMENTS:
    - message_id (str, required): WhatsApp message ID of the audio/voice note.
    - chat_jid (str, required): Chat JID where the voice note was received.

    RETURNS:
    Dictionary with `success` (bool), `text` (str), `audio_file` (str), and transcription metadata (or `provider='download_only'` and `message` on fallback; `success: False` and `error` if media download fails).
    """
    return _wa_transcribe_voice(message_id, chat_jid)


# =========================================================================
# 2. CONVERSATIONS & CHAT HISTORY TOOLS
# =========================================================================

@mcp.tool()
def whatsapp_list_chats(
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active"
) -> List[Dict[str, Any]]:
    """
    List stored WhatsApp conversations (DMs, groups, and channels when querying the bridge HTTP API) sorted by activity or name.

    WHEN TO USE:
    - Discovering chat JIDs, group names, and contact numbers before sending, listing messages, or forwarding.
    - Finding recent conversations in the bridge store.

    ARGUMENTS:
    - query (str, optional): Case-insensitive substring filter matching chat name or JID.
    - limit (int, optional): Maximum number of chats to return (default: 20).
    - page (int, optional): Zero-based page offset for pagination when reading local SQLite (default: 0).
    - include_last_message (bool, optional): Include the last message snippet/sender when reading local SQLite (default: True).
    - sort_by (str, optional): Sort order in local SQLite mode: 'last_active' (default) or 'name'.

    RETURNS:
    List of Chat objects containing `jid`, `name`, `last_message_time`, `last_message`, `last_sender`, and `last_is_from_me`.
    """
    return _wa_list_chats(query=query, limit=limit, page=page, include_last_message=include_last_message, sort_by=sort_by)


@mcp.tool()
def whatsapp_list_channels() -> Dict[str, Any]:
    """
    List all WhatsApp Channels / Newsletters followed or managed by the connected WhatsApp account.

    WHEN TO USE:
    - Discovering channel JIDs (`@newsletter`) to read posts from (`whatsapp_list_messages`), forward posts from (`whatsapp_forward_message`), or post to (if admin/owner).

    ARGUMENTS:
    - None.

    RETURNS:
    Dictionary with `success` (bool), `count` (int), and `channels` (list of dicts with `jid`, `name`, `description`, `role`, `subscribers`, `invite_code`, `is_admin`), or `success: False` and `error` (str) on failure.
    """
    return _wa_list_channels()


@mcp.tool()
def whatsapp_list_messages(
    chat_jid: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    before: Optional[str] = None,
    after: Optional[str] = None,
    include_context: bool = True
) -> str:
    """
    Retrieve and search stored WhatsApp messages with optional date filters, pagination, and media/message ID tags.

    WHEN TO USE:
    - Reading recent messages from a DM, group (`@g.us`), or channel (`@newsletter`).
    - Finding the `message_id` and `chat_jid` needed for `whatsapp_forward_message`, `whatsapp_download_media`, `whatsapp_react_to_message`, or `whatsapp_delete_message`.
    - Searching message text by keyword or time range.

    ARGUMENTS:
    - chat_jid (str, optional): Filter to a specific chat, group, or channel JID.
    - query (str, optional): Case-insensitive substring to search within message text/captions.
    - limit (int, optional): Maximum messages to return (default: 20).
    - page (int, optional): Zero-based page offset for pagination (default: 0).
    - before (str, optional): ISO-8601 timestamp upper bound (exclusive).
    - after (str, optional): ISO-8601 timestamp lower bound (exclusive).
    - include_context (bool, optional): Include 1 message before and after each match when reading local SQLite (default: True; ignored in HTTP fallback mode).

    RETURNS:
    Formatted text listing matching messages with timestamps, chat names, sender names, message content, and `[media_type - Message ID: ... - Chat JID: ...]` tags when media is present.
    """
    return _wa_list_messages(
        after=after, before=before, chat_jid=chat_jid, query=query,
        limit=limit, page=page, include_context=include_context
    )


# =========================================================================
# 3. COMMUNITY & SUBGROUP MANAGEMENT (WHATSAPP COMMUNITIES)
# =========================================================================

@mcp.tool()
def whatsapp_list_community_subgroups(community_jid: str) -> Dict[str, Any]:
    """
    List all child subgroups linked under a WhatsApp Community parent.

    WHEN TO USE:
    - Discovering all subgroups linked under a WhatsApp Community parent JID.
    - Verifying community structure and subgroup JIDs.

    ARGUMENTS:
    - community_jid (str, required): JID of the parent WhatsApp Community (e.g. '120363...@g.us'; `@g.us` is appended if omitted).

    RETURNS:
    Dictionary with `success` (bool), `community_jid` (str), and `subgroups` (list of subgroup metadata objects from WhatsApp), or `success: False` and `error` (str) on failure.
    """
    return _wa_list_community_subgroups(community_jid)


@mcp.tool()
def whatsapp_link_group_to_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """
    Link an existing WhatsApp group into a parent WhatsApp Community.

    WHEN TO USE:
    - Attaching an existing group into a WhatsApp Community parent.

    ARGUMENTS:
    - community_jid (str, required): JID of the parent community (`@g.us` appended if omitted).
    - group_jid (str, required): JID of the group to link (`@g.us` appended if omitted).

    RETURNS:
    Dictionary with `success` (bool), `community_jid` (str), and `group_jid` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_link_group_to_community(community_jid, group_jid)


@mcp.tool()
def whatsapp_unlink_group_from_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """
    Unlink / remove a subgroup from a WhatsApp Community parent.

    WHEN TO USE:
    - Detaching a subgroup from a WhatsApp Community parent.

    ARGUMENTS:
    - community_jid (str, required): JID of the parent community (`@g.us` appended if omitted).
    - group_jid (str, required): JID of the subgroup to unlink (`@g.us` appended if omitted).

    RETURNS:
    Dictionary with `success` (bool), `community_jid` (str), and `group_jid` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_unlink_group_from_community(community_jid, group_jid)


# =========================================================================
# 4. GROUP & PARTICIPANT ADMINISTRATION
# =========================================================================

@mcp.tool()
def whatsapp_create_group(
    name: str,
    participants: List[str],
    is_community: bool = False
) -> Dict[str, Any]:
    """
    Create a new WhatsApp Group or Community parent with initial participants.

    WHEN TO USE:
    - Creating a new WhatsApp group with one or more initial members.
    - Creating a new WhatsApp Community parent container (`is_community=True`).

    ARGUMENTS:
    - name (str, required): Title/name of the new group or community.
    - participants (list of str, required): Phone numbers or user JIDs of initial members.
    - is_community (bool, optional): Set True to create a Community parent instead of a standard group (default: False).

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), `name` (str), and `is_community` (bool) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_create_group(name, participants, is_community)


@mcp.tool()
def whatsapp_get_group_info(group_jid: str) -> Dict[str, Any]:
    """
    Retrieve metadata, topic/description, owner, and participant roster for a WhatsApp group.

    WHEN TO USE:
    - Checking group name, description, admins, or member JIDs/phone numbers before moderating or messaging.

    ARGUMENTS:
    - group_jid (str, required): Group JID (e.g. '120363...@g.us'; `@g.us` appended if omitted).

    RETURNS:
    Dictionary with `success` (bool), `jid` (str), `name` (str), `topic` (str), `owner_jid` (str), `participant_count` (int), and `participants` (list of dicts with `jid`, `phone_number`, `lid`, `is_admin`, `is_superadmin`, `display_name`), or `error` (str) on failure.
    """
    return _wa_get_group_info(group_jid)


@mcp.tool()
def whatsapp_get_group_invite_link(group_jid: str, reset: bool = False) -> Dict[str, Any]:
    """
    Retrieve or regenerate the WhatsApp invite link (`https://chat.whatsapp.com/...`) for a group.

    WHEN TO USE:
    - Fetching a group's shareable invite URL (requires admin permissions in the group).
    - Revoking the old invite link and issuing a fresh one (`reset=True`).

    ARGUMENTS:
    - group_jid (str, required): Group JID (`@g.us` appended if omitted).
    - reset (bool, optional): If True, revokes the existing invite link and generates a new one (default: False).

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), and `invite_link` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_get_group_invite_link(group_jid, reset=reset)


@mcp.tool()
def whatsapp_update_group_participants(
    group_jid: str,
    participants: List[str],
    action: str = "add"
) -> Dict[str, Any]:
    """
    Add, remove, promote to admin, or demote participants in a WhatsApp group.

    WHEN TO USE:
    - Adding new members to a group (`action='add'`).
    - Removing members (`action='remove'`), promoting to admin (`action='promote'`), or demoting admins (`action='demote'`).

    ARGUMENTS:
    - group_jid (str, required): Group JID (`@g.us` appended if omitted).
    - participants (list of str, required): List of phone numbers or user JIDs.
    - action (str, optional): One of `'add'` (default), `'remove'`, `'promote'`, or `'demote'`.

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), `action` (str), and `results` from WhatsApp on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_update_group_participants(group_jid, participants, action)


@mcp.tool()
def whatsapp_extract_group_contacts(
    group_jid: str,
    include_admins_only: bool = False
) -> Dict[str, Any]:
    """
    Extract cleaned phone numbers (E.164 `+...`), JIDs, admin flags, and display names from a WhatsApp group's participants.

    WHEN TO USE:
    - Exporting a group's member or admin contact list.

    ARGUMENTS:
    - group_jid (str, required): Group JID (`@g.us` appended if omitted).
    - include_admins_only (bool, optional): If True, includes only group admins and superadmins (default: False).

    RETURNS:
    Dictionary with `success` (bool), `group_name` (str), `group_jid` (str), `total_extracted` (int), `contacts` (list of dicts with `phone_number`, `e164`, `jid`, `is_admin`, `display_name`), and `phone_numbers_only` (list of E.164 strings), or `success: False` and `error` (str) on failure.
    """
    return _wa_extract_group_contacts(group_jid, include_admins_only=include_admins_only)


@mcp.tool()
def whatsapp_ban_and_clean_spammer(
    group_jid: str,
    spammer_jid: str,
    message_id: Optional[str] = None,
    block: bool = True
) -> Dict[str, Any]:
    """
    Moderation workflow: optionally delete a spam message, remove the user from the group, and optionally block them.

    WHEN TO USE:
    - Moderating group spam by deleting an offending message, kicking the sender from the group, and blocking them in one call.

    ARGUMENTS:
    - group_jid (str, required): Group JID where the spam occurred.
    - spammer_jid (str, required): Spammer's user JID (e.g. '919876543210@s.whatsapp.net'; bare numbers work for kick, full JID required for block).
    - message_id (str, optional): Message ID to revoke/delete before removing the user.
    - block (bool, optional): If True (default), also blocks `spammer_jid` from private messaging.

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), `spammer_jid` (str), `message_revoked` (bool), `user_removed` (bool), `user_blocked` (bool), and `errors` (list of str).
    """
    return _wa_ban_and_clean_spammer(group_jid, spammer_jid, message_id=message_id, block=block)


@mcp.tool()
def whatsapp_set_group_name(group_jid: str, name: str) -> Dict[str, Any]:
    """
    Update a WhatsApp group's title / subject.

    WHEN TO USE:
    - Renaming a WhatsApp group (requires admin permissions if group info is restricted).

    ARGUMENTS:
    - group_jid (str, required): Group JID (`@g.us` appended if omitted).
    - name (str, required): New title for the group.

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), and `name` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_set_group_name(group_jid, name)


@mcp.tool()
def whatsapp_set_group_topic(group_jid: str, topic: str) -> Dict[str, Any]:
    """
    Update a WhatsApp group's description / topic.

    WHEN TO USE:
    - Setting or updating the group description text (requires admin permissions if group info is restricted).

    ARGUMENTS:
    - group_jid (str, required): Group JID (`@g.us` appended if omitted).
    - topic (str, required): New description/topic text (pass empty string "" to clear).

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), and `topic` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_set_group_topic(group_jid, topic)


@mcp.tool()
def whatsapp_set_group_photo(group_jid: str, photo_path: str) -> Dict[str, Any]:
    """
    Update or remove a WhatsApp group's profile picture / icon.

    WHEN TO USE:
    - Setting a new group icon from a local image file, or clearing it (if `photo_path` is empty/non-existent, sends empty image bytes to remove the group photo).

    ARGUMENTS:
    - group_jid (str, required): Group JID (`@g.us` appended if omitted).
    - photo_path (str, required): Local filesystem path to the image file (or empty string to remove the photo).

    RETURNS:
    Dictionary with `success` (bool), `group_jid` (str), and `picture_id` (str) on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_set_group_photo(group_jid, photo_path=photo_path)


# =========================================================================
# 5. CONTACTS & USER PRIVACY
# =========================================================================

@mcp.tool()
def whatsapp_search_contacts(query: str) -> Dict[str, Any]:
    """
    Search stored WhatsApp direct contacts by name, phone number, or JID.

    WHEN TO USE:
    - Looking up a contact's JID or phone number from previously seen direct chats in the bridge store.

    ARGUMENTS:
    - query (str, required): Case-insensitive substring to match against contact name or JID/phone number.

    RETURNS:
    Dictionary with `success` (bool) and `results` (list of Contact objects with `phone_number`, `name`, `jid`).
    """
    return {"success": True, "results": _wa_search_contacts(query)}


@mcp.tool()
def whatsapp_block_contact(phone_number: str, action: str = "block") -> Dict[str, Any]:
    """
    Block or unblock a WhatsApp user JID.

    WHEN TO USE:
    - Blocking unwanted callers/senders or unblocking a previously blocked contact.

    ARGUMENTS:
    - phone_number (str, required): Full WhatsApp user JID (e.g. `'919876543210@s.whatsapp.net'`). Note: despite the parameter name, the bridge parses this strictly as a JID and requires the `@s.whatsapp.net` (or `@lid`) domain.
    - action (str, optional): `'block'` (default) or `'unblock'`.

    RETURNS:
    Dictionary with `success` (bool), `jid` (str), `action` (str), and `blocklist` on success, or `success: False` and `error` (str) on failure.
    """
    return _wa_block_contact(phone_number, action)


# =========================================================================
# 6. SYSTEM STATUS & CONNECTION HEALTH
# =========================================================================

@mcp.tool()
def whatsapp_get_status(webhook_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Inspect WhatsApp Go bridge connection/auth status, view or set the incoming webhook URL, and inspect Groq Whisper pool health.

    WHEN TO USE:
    - Checking whether WhatsApp is connected and logged in (e.g. diagnosing disconnect/logout before opening the QR login UI).
    - Viewing or updating the real-time incoming message webhook URL.
    - Checking configured Groq API keys for voice transcription.

    ARGUMENTS:
    - webhook_url (str, optional): If provided, updates the bridge's real-time webhook URL (pass "" to clear). If omitted (`None`), retrieves the current webhook URL without modifying it.

    RETURNS:
    Dictionary with `success` (bool), `bridge_auth` (dict with `connected`, `logged_in`, `phone`, `jid`, `push_name`, `state`, `qr_available`), `webhook` (dict), and `speech_to_text_pool` (dict).
    """
    auth = _wa_get_auth_status()
    webhook = _wa_set_webhook_url(webhook_url)
    pool = _wa_get_transcriber_pool_status()
    return {
        "success": True,
        "bridge_auth": auth,
        "webhook": webhook,
        "speech_to_text_pool": pool
    }


# =========================================================================
# 7. CONSOLIDATED ACTION ROUTERS (BACKWARD COMPATIBILITY)
# =========================================================================

@mcp.tool()
def whatsapp_message_action(
    chat_jid: str,
    action: str,
    message_id: str,
    emoji: str = "👍",
    sender_jid: Optional[str] = None
) -> Dict[str, Any]:
    """
    Consolidated action router on an existing WhatsApp message: delete, react, mark_read, or download.

    WHEN TO USE:
    - Performing a message action via a single unified tool when preferred over the dedicated `whatsapp_delete_message`, `whatsapp_react_to_message`, `whatsapp_mark_as_read`, or `whatsapp_download_media` tools. Note: for forwarding, use `whatsapp_forward_message`.

    ARGUMENTS:
    - chat_jid (str, required): Chat, group, or channel JID containing the message.
    - action (str, required): One of `'delete'`, `'react'`, `'mark_read'`, or `'download'`.
    - message_id (str, required): ID of the target message.
    - emoji (str, optional): Emoji character used when `action='react'` (default: '👍'; pass "" to remove).
    - sender_jid (str, optional): Sender JID used when `action='delete'` (admin delete in group) or `action='mark_read'`.

    RETURNS:
    Action-specific result: dict with `success` (bool) and response fields for `'delete'`, `'react'`, `'download'`, or unknown action; tuple of `(success: bool, message: str)` when `action='mark_read'`.
    """
    if action == "delete":
        return _wa_delete_message(chat_jid, message_id, sender_jid)
    elif action == "react":
        return _wa_react_to_message(chat_jid, message_id, emoji)
    elif action == "mark_read":
        return _wa_mark_as_read(chat_jid, message_id, sender_jid)
    elif action == "download":
        path = _wa_download_media(message_id, chat_jid)
        return {
            "success": bool(path),
            "file_path": path,
            "message_id": message_id,
            "chat_jid": chat_jid
        }
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


@mcp.tool()
def whatsapp_manage_contact(
    target: str,
    action: str = "get_info",
    include_last_message: bool = True,
    is_typing: bool = True,
    is_recording: bool = False
) -> Dict[str, Any]:
    """
    Consolidated contact & chat utility: inspect chat/group metadata, search contacts, block/unblock a JID, or broadcast chat presence.

    WHEN TO USE:
    - Performing contact or chat inspection, contact search, block/unblock, or typing/recording presence from a single router tool.

    ARGUMENTS:
    - target (str, required): Search query (for `action='search'`), user JID (required for `'block'`/`'unblock'`), or phone/chat/group/channel JID (for `'get_info'` or `'set_presence'`).
    - action (str, optional): One of `'get_info'` (default), `'search'`, `'block'`, `'unblock'`, or `'set_presence'`.
    - include_last_message (bool, optional): Include last message metadata when `action='get_info'` (default: True).
    - is_typing (bool, optional): Broadcast typing presence when `action='set_presence'` (default: True).
    - is_recording (bool, optional): Broadcast recording audio presence when `action='set_presence'` (default: False).

    RETURNS:
    Dictionary whose shape depends on `action`: search results (`success`, `results`), block/presence bridge response, or info dict (`target`, `chat`, plus `group_metadata` for groups or `last_interaction` for direct/channel chats).
    """
    target = target.strip()
    if action == "search":
        return {"success": True, "results": _wa_search_contacts(target)}
    elif action in ["block", "unblock"]:
        return _wa_block_contact(target, action)
    elif action == "set_presence":
        return _wa_set_presence(target, is_typing, is_recording)
    else:
        result: Dict[str, Any] = {"target": target}
        if target.endswith("@g.us"):
            result["group_metadata"] = _wa_get_group_info(target)
            chat_obj = _wa_get_chat(target, include_last_message)
            result["chat"] = chat_obj.__dict__ if chat_obj else None
            return result
        if not target.endswith("@s.whatsapp.net") and not target.endswith("@newsletter"):
            chat_obj = _wa_get_direct_chat_by_contact(target)
        else:
            chat_obj = _wa_get_chat(target, include_last_message)
        result["chat"] = chat_obj.__dict__ if chat_obj else None
        last_interaction = _wa_get_last_interaction(chat_obj.jid if chat_obj else target)
        result["last_interaction"] = last_interaction.__dict__ if last_interaction else None
        return result


@mcp.tool()
def whatsapp_manage_group(
    action: str = "get_info",
    group_jid: Optional[str] = None,
    name: Optional[str] = None,
    topic: Optional[str] = None,
    photo_path: Optional[str] = None,
    participants: Optional[List[str]] = None,
    is_community: bool = False,
    spammer_jid: Optional[str] = None,
    message_id: Optional[str] = None,
    community_jid: Optional[str] = None
) -> Dict[str, Any]:
    """
    Unified group, community, and channel administration router tool.

    WHEN TO USE:
    - Managing WhatsApp groups, communities, participants, and listing subscribed channels through a single action-routed tool.

    ARGUMENTS:
    - action (str, optional): One of `'get_info'` (default), `'create'`, `'get_invite_link'`, `'update_info'`, `'add_members'`/`'add'`, `'remove_members'`/`'remove'`/`'kick'`, `'promote_admins'`/`'promote'`, `'demote_admins'`/`'demote'`, `'extract_contacts'`, `'ban_spammer'`, `'link_to_community'`, `'unlink_from_community'`/`'unlink_community'`, `'list_channels'`, or `'list_subgroups'`.
    - group_jid (str, optional): Target group JID (required for all actions except `'list_channels'`, `'list_subgroups'`, and `'create'`).
    - name (str, optional): Group/community name for `'create'` or `'update_info'`.
    - topic (str, optional): Group description/topic for `'update_info'`.
    - photo_path (str, optional): Local image path for group icon in `'update_info'`.
    - participants (list of str, optional): Phone numbers or user JIDs for `'create'` or participant add/remove/promote/demote actions.
    - is_community (bool, optional): Set True with `action='create'` to create a Community parent (default: False).
    - spammer_jid (str, optional): Target user JID for `'ban_spammer'` (also used as fallback target for member actions if `participants` is omitted).
    - message_id (str, optional): Spam message ID to delete in `'ban_spammer'`.
    - community_jid (str, optional): Parent community JID for `'list_subgroups'`, `'link_to_community'`, or `'unlink_from_community'`.

    RETURNS:
    Dictionary with `success` (bool) and action-specific metadata or `error` (str) on failure.
    """
    if action == "list_channels":
        return _wa_list_channels()
    if action == "list_subgroups":
        c_jid = community_jid or group_jid
        if not c_jid:
            return {"success": False, "error": "community_jid or group_jid required to list subgroups"}
        return _wa_list_community_subgroups(c_jid)
    if action == "create":
        if not name or not participants:
            return {"success": False, "error": "name and participants required to create group"}
        return _wa_create_group(name, participants, is_community)
    if not group_jid:
        return {"success": False, "error": "group_jid required"}
    if action == "get_info":
        return _wa_get_group_info(group_jid)
    elif action == "get_invite_link":
        return _wa_get_group_invite_link(group_jid)
    elif action == "update_info":
        res = {}
        if name:
            res["name"] = _wa_set_group_name(group_jid, name)
        if topic:
            res["topic"] = _wa_set_group_topic(group_jid, topic)
        if photo_path:
            res["photo"] = _wa_set_group_photo(group_jid, photo_path=photo_path)
        return {"success": True, "updated": res}
    elif action in ["add_members", "add", "remove_members", "remove", "kick", "promote_admins", "promote", "demote_admins", "demote"]:
        act_map = {
            "add_members": "add",
            "add": "add",
            "remove_members": "remove",
            "remove": "remove",
            "kick": "remove",
            "promote_admins": "promote",
            "promote": "promote",
            "demote_admins": "demote",
            "demote": "demote"
        }
        targets = participants or ([spammer_jid] if spammer_jid else [])
        if not targets:
            return {"success": False, "error": f"participants list or target JID required for action '{action}'"}
        return _wa_update_group_participants(group_jid, targets, act_map[action])
    elif action == "extract_contacts":
        return _wa_extract_group_contacts(group_jid)
    elif action == "ban_spammer":
        if not spammer_jid:
            return {"success": False, "error": "spammer_jid required"}
        return _wa_ban_and_clean_spammer(group_jid, spammer_jid, message_id=message_id, block=True)
    elif action == "link_to_community":
        if not community_jid:
            return {"success": False, "error": "community_jid required"}
        return _wa_link_group_to_community(community_jid, group_jid)
    elif action in ("unlink_from_community", "unlink_community"):
        if not community_jid:
            return {"success": False, "error": "community_jid required"}
        return _wa_unlink_group_from_community(community_jid, group_jid)
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


if __name__ == "__main__":
    mcp.run()