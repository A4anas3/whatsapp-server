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
    Unified WhatsApp messaging tool: send text, media files with captions, native voice notes, status stories, or bulk broadcasts.

    WHEN TO USE:
    - Messaging candidates or students directly on WhatsApp using their phone number or JID.
    - Sending batch announcements, study materials, or meeting reminders into WhatsApp groups.
    - Posting WhatsApp Status stories (set recipient='status').
    - Sending broadcast messages to multiple phone numbers with jitter delay.

    ARGUMENTS:
    - recipient / target (str or list, required): Single phone number ('+919876543210' or '919876543210'), group JID ('123...@g.us'), channel JID ('123...@newsletter'), 'status' (to post to WhatsApp Stories), OR list of phone numbers.
    - message / text (str, required): Text message body or media caption.
    - media_path / media_url (str, optional): Filesystem path or URL to an image, PDF, audio, or video file.
    - is_voice_note (bool, optional): Set True to send audio formatted as a native WhatsApp push-to-talk voice note with waveform audio.
    - typing_delay (int, optional): Seconds of live typing presence to simulate before sending.
    - delay_seconds (float, optional): Anti-ban jitter delay between recipients when sending in bulk.

    RETURNS:
    JSON dictionary with success status and delivery confirmation.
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
    Send a document, image, PDF, audio, or video file to a WhatsApp chat or group.

    WHEN TO USE:
    - Sharing mock test PDFs, study material, schedule sheets, or feedback documents with candidates.
    - Uploading infographics or screenshots into candidate groups.

    ARGUMENTS:
    - recipient (str, required): Target phone number (+91...), user JID, or group JID (...@g.us).
    - file_path (str, required): Filesystem path to the file to send.
    - caption (str, optional): Text caption accompanying the file.

    RETURNS:
    JSON dictionary confirming file dispatch.
    """
    ok, msg = _wa_send_file(recipient, file_path, caption=caption)
    return {"success": ok, "message": msg}


@mcp.tool()
def whatsapp_download_media(
    message_id: str,
    chat_jid: str
) -> Dict[str, Any]:
    """
    Download a photo, video, voice note, PDF document, or audio attachment from a WhatsApp message to local disk.

    WHEN TO USE:
    - Downloading student handwritten answer sheets, homework images, or PPDT story sheets sent via WhatsApp.
    - Saving candidate voice notes for speech evaluation or Groq Whisper transcription.
    - Extracting documents sent into WhatsApp groups.

    ARGUMENTS:
    - message_id (str, required): WhatsApp message ID containing the media.
    - chat_jid (str, required): Chat JID (e.g. '919876543210@s.whatsapp.net' or '120363...@g.us') where the message was sent.

    RETURNS:
    JSON dictionary with:
    - success (bool): True if downloaded.
    - file_path (str): Absolute filesystem path to the downloaded media file.
    - message_id (str): Message ID.
    - chat_jid (str): Chat JID.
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
    - Moderating groups: deleting spam, offensive messages, or unauthorized links.
    - Retracting accidentally sent announcements or messages.

    ARGUMENTS:
    - chat_jid (str, required): Chat or group JID where the message is located.
    - message_id (str, required): The ID of the message to revoke.
    - sender_jid (str, optional): If deleting another user's message in a group as admin, their sender JID.

    RETURNS:
    JSON dictionary confirming message deletion.
    """
    return _wa_delete_message(chat_jid, message_id, sender_jid)


@mcp.tool()
def whatsapp_react_to_message(
    chat_jid: str,
    message_id: str,
    emoji: str = "👍"
) -> Dict[str, Any]:
    """
    Add or remove an emoji reaction on a WhatsApp message.

    WHEN TO USE:
    - Acknowledging candidate answers or queries (e.g. '👍', '❤️', '🔥', '👏', '✅').
    - Clearing a reaction by passing emoji="".

    ARGUMENTS:
    - chat_jid (str, required): Chat or group JID.
    - message_id (str, required): Message ID.
    - emoji (str, optional): Emoji character (default: '👍'). Pass "" to remove reaction.

    RETURNS:
    JSON dictionary confirming reaction.
    """
    return _wa_react_to_message(chat_jid, message_id, emoji)


@mcp.tool()
def whatsapp_mark_as_read(
    chat_jid: str,
    message_id: str,
    sender_jid: Optional[str] = None
) -> Dict[str, Any]:
    """
    Mark a WhatsApp message as read, triggering double blue ticks.

    WHEN TO USE:
    - Marking incoming candidate messages as read after ingestion.

    ARGUMENTS:
    - chat_jid (str, required): Chat or group JID.
    - message_id (str, required): Message ID to mark read.
    - sender_jid (str, optional): Sender JID for group messages.

    RETURNS:
    JSON dictionary confirming read status.
    """
    return _wa_mark_as_read(chat_jid, message_id, sender_jid)


@mcp.tool()
def whatsapp_set_presence(
    chat_jid: str,
    is_typing: bool = True,
    is_recording: bool = False
) -> Dict[str, Any]:
    """
    Broadcast live 'typing...' or 'recording audio...' presence in a WhatsApp chat.

    WHEN TO USE:
    - Simulating natural human typing before dispatching an answer.
    - Showing audio recording presence before sending a voice note.

    ARGUMENTS:
    - chat_jid (str, required): Target user or group JID.
    - is_typing (bool, optional): Broadcast typing indicator (default: True).
    - is_recording (bool, optional): Broadcast audio recording indicator (default: False).

    RETURNS:
    JSON dictionary confirming presence broadcast.
    """
    return _wa_set_presence(chat_jid, is_typing, is_recording)


@mcp.tool()
def whatsapp_post_status(
    caption: str = "",
    media_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Publish a new WhatsApp Status story (text or media) visible to all saved contacts.

    WHEN TO USE:
    - Broadcasting daily motivational quotes, SSB tip of the day, or announcement stories.
    - Sharing webinars or new batch launch graphics to contacts.

    ARGUMENTS:
    - caption (str, optional): Text caption or text story content.
    - media_path (str, optional): Path to photo or video to post as story.

    RETURNS:
    JSON dictionary confirming story publication.
    """
    ok, msg = _wa_post_status(caption, media_path)
    return {"success": ok, "message": msg}


@mcp.tool()
def whatsapp_transcribe_voice(
    message_id: str,
    chat_jid: str
) -> Dict[str, Any]:
    """
    Transcribe a WhatsApp audio voice note into text using Groq Whisper.

    WHEN TO USE:
    - Converting candidate voice messages or audio answers into searchable text.
    - Ingesting student spoken queries into the AI agent workflow.

    ARGUMENTS:
    - message_id (str, required): WhatsApp message ID of the voice note.
    - chat_jid (str, required): Chat JID where the voice note was sent.

    RETURNS:
    JSON dictionary with transcribed text and model metadata.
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
    List WhatsApp conversations (groups and DMs) sorted by activity with unread message counts.

    WHEN TO USE:
    - Discovering chat JIDs, group names, and candidate phone numbers.
    - Finding recent chats to monitor.

    ARGUMENTS:
    - query (str, optional): Filter chats by name or phone number.
    - limit (int, optional): Number of chats to return (default: 20).
    - page (int, optional): Page offset for pagination.
    - include_last_message (bool, optional): Include last message snippet (default: True).
    - sort_by (str, optional): 'last_active' or 'name'.

    RETURNS:
    List of chat objects with jid, name, unread_count, and last_message snippet.
    """
    return _wa_list_chats(query=query, limit=limit, page=page, include_last_message=include_last_message, sort_by=sort_by)


@mcp.tool()
def whatsapp_list_channels() -> Dict[str, Any]:
    """
    List all WhatsApp Channels / Newsletters followed or managed by the connected WhatsApp account.

    WHEN TO USE:
    - Discovering owned or followed newsletter channels for broadcasting updates.

    RETURNS:
    JSON dictionary with list of channels and their follower counts.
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
    Retrieve and search WhatsApp messages matching criteria with media tags and pagination.

    WHEN TO USE:
    - Ingesting message history from a candidate or group.
    - Searching for specific keywords or questions in past conversations.

    ARGUMENTS:
    - chat_jid (str, optional): Target chat or group JID.
    - query (str, optional): Keyword to search within messages.
    - limit (int, optional): Max messages to return (default: 20).
    - page (int, optional): Page offset.
    - before / after (str, optional): ISO date filters.
    - include_context (bool, optional): Include sender info and media tags.

    RETURNS:
    String / JSON representation of message history.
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
    - Discovering all batch groups, subject discussion groups, or cohort channels linked under a master WhatsApp Community.
    - Verifying community hierarchy and group membership.

    ARGUMENTS:
    - community_jid (str, required): The JID of the parent WhatsApp Community (e.g. '120363...@g.us').

    RETURNS:
    JSON dictionary with:
    - success (bool): True if retrieved.
    - community_jid (str): Community JID.
    - subgroups (list): Array of linked group objects with jid, name, participant_count, and link status.
    """
    return _wa_list_community_subgroups(community_jid)


@mcp.tool()
def whatsapp_link_group_to_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """
    Link an existing WhatsApp group into a parent WhatsApp Community.

    WHEN TO USE:
    - Organizing candidate cohorts by attaching newly formed batch groups into the master academy community.

    ARGUMENTS:
    - community_jid (str, required): JID of the parent community.
    - group_jid (str, required): JID of the group to link.

    RETURNS:
    JSON dictionary confirming group was linked.
    """
    return _wa_link_group_to_community(community_jid, group_jid)


@mcp.tool()
def whatsapp_unlink_group_from_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """
    Unlink / remove a subgroup from a WhatsApp Community parent.

    WHEN TO USE:
    - Detaching an archived or completed batch group from the active parent community.
    - Reorganizing community subgroup structure.

    ARGUMENTS:
    - community_jid (str, required): JID of the parent community.
    - group_jid (str, required): JID of the subgroup to remove from the community.

    RETURNS:
    JSON dictionary confirming group was unlinked.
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
    Create a new WhatsApp Group or Community parent and add initial members.

    WHEN TO USE:
    - Setting up a new candidate batch, study group, or webinar discussion group.
    - Creating a new parent community container (set is_community=True).

    ARGUMENTS:
    - name (str, required): Name of the new group or community.
    - participants (list of str, required): Phone numbers (+91...) or user JIDs of initial members.
    - is_community (bool, optional): Set to True to create a Community parent rather than a standard group.

    RETURNS:
    JSON dictionary with new group JID and creation status.
    """
    return _wa_create_group(name, participants, is_community)


@mcp.tool()
def whatsapp_get_group_info(group_jid: str) -> Dict[str, Any]:
    """
    Retrieve metadata, description, topic, and complete participant roster for a WhatsApp group.

    WHEN TO USE:
    - Checking group size, admin roster, and member list before broadcasting or moderating.

    ARGUMENTS:
    - group_jid (str, required): Group JID ('120363...@g.us').

    RETURNS:
    JSON dictionary with group metadata, owner, admins, and full participant roster.
    """
    return _wa_get_group_info(group_jid)


@mcp.tool()
def whatsapp_get_group_invite_link(group_jid: str, reset: bool = False) -> Dict[str, Any]:
    """
    Retrieve or regenerate the public invite link (chat.whatsapp.com/...) for a WhatsApp group.

    WHEN TO USE:
    - Sharing group invite links with candidates on Telegram, website, or email.
    - Revoking/resetting an old invite link to prevent unauthorized entries.

    ARGUMENTS:
    - group_jid (str, required): Group JID.
    - reset (bool, optional): If True, revokes existing invite link and generates a new one.

    RETURNS:
    JSON dictionary with the invite link URL.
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
    - Enrolling new candidates into a batch (action='add').
    - Removing graduated or disruptive members (action='remove').
    - Promoting mentors or co-instructors to admin (action='promote').
    - Demoting admins to regular members (action='demote').

    ARGUMENTS:
    - group_jid (str, required): Group JID.
    - participants (list of str, required): List of phone numbers or user JIDs.
    - action (str, optional): 'add', 'remove', 'promote', 'demote' (default: 'add').

    RETURNS:
    JSON dictionary confirming participant updates.
    """
    return _wa_update_group_participants(group_jid, participants, action)


@mcp.tool()
def whatsapp_extract_group_contacts(
    group_jid: str,
    include_admins_only: bool = False
) -> Dict[str, Any]:
    """
    Extract and clean all international phone numbers (+91...) and contact names from a WhatsApp group.

    WHEN TO USE:
    - Exporting student contact lists for CRM synchronization, attendance tracking, or follow-up SMS.
    - Auditing member phone numbers across groups.

    ARGUMENTS:
    - group_jid (str, required): Group JID.
    - include_admins_only (bool, optional): If True, extracts only admin phone numbers.

    RETURNS:
    JSON dictionary with extracted contacts list containing phone numbers, names, and admin flags.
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
    1-Click anti-spam action: delete spam message, kick spammer from group, and block user.

    WHEN TO USE:
    - Instantly dealing with spammers, scammers, or unauthorized marketing bots in candidate groups.

    ARGUMENTS:
    - group_jid (str, required): Group JID where spam occurred.
    - spammer_jid (str, required): Spammer's phone number or JID.
    - message_id (str, optional): Message ID to delete.
    - block (bool, optional): If True (default), permanently blocks user from private messaging.

    RETURNS:
    JSON dictionary confirming ban, kick, and deletion.
    """
    return _wa_ban_and_clean_spammer(group_jid, spammer_jid, message_id=message_id, block=block)


@mcp.tool()
def whatsapp_set_group_name(group_jid: str, name: str) -> Dict[str, Any]:
    """Update WhatsApp group title."""
    return _wa_set_group_name(group_jid, name)


@mcp.tool()
def whatsapp_set_group_topic(group_jid: str, topic: str) -> Dict[str, Any]:
    """Update WhatsApp group description / topic."""
    return _wa_set_group_topic(group_jid, topic)


@mcp.tool()
def whatsapp_set_group_photo(group_jid: str, photo_path: str) -> Dict[str, Any]:
    """Update WhatsApp group avatar profile picture."""
    return _wa_set_group_photo(group_jid, photo_path=photo_path)


# =========================================================================
# 5. CONTACTS & USER PRIVACY
# =========================================================================

@mcp.tool()
def whatsapp_search_contacts(query: str) -> Dict[str, Any]:
    """Search saved WhatsApp contacts by name or phone number."""
    return {"success": True, "results": _wa_search_contacts(query)}


@mcp.tool()
def whatsapp_block_contact(phone_number: str, action: str = "block") -> Dict[str, Any]:
    """Block or unblock a contact on WhatsApp."""
    return _wa_block_contact(phone_number, action)


# =========================================================================
# 6. SYSTEM STATUS & CONNECTION HEALTH
# =========================================================================

@mcp.tool()
def whatsapp_get_status(webhook_url: Optional[str] = None) -> Dict[str, Any]:
    """Inspect WhatsApp Go bridge connection state, configure webhook URL, and inspect Groq Whisper pool health."""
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
    """Consolidated action router on existing WhatsApp messages: delete, react, mark_read, download."""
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
    """Inspect contact/chat metadata, search contacts, block/unblock users, or broadcast presence."""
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
    """Unified group, community, and newsletter administration tool."""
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