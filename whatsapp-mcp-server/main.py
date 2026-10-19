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
    update_group_participants as _wa_update_group_participants,
    link_group_to_community as _wa_link_group_to_community,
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
# 1. MESSAGING & MEDIA TOOLS (Unified text, media, voice, bulk)
# =========================================================================

@mcp.tool()
def whatsapp_send_message(
    recipient: Any,
    message: str = "",
    media_path: Optional[str] = None,
    is_voice_note: bool = False,
    typing_delay: int = 0,
    delay_seconds: float = 2.0
) -> Dict[str, Any]:
    """Unified WhatsApp messaging tool: send text, media files with captions, native voice notes, or bulk messages.
    - recipient: Single phone number/JID (e.g. '1234567890' or '123...@g.us') OR list of recipients for bulk dispatch.
    - media_path: Path to photo, video, PDF document, or audio.
    - is_voice_note: Set True to send audio as a native WhatsApp voice note with waveform audio.
    """
    if isinstance(recipient, list) or (isinstance(recipient, str) and "," in recipient):
        targets = recipient if isinstance(recipient, list) else [t.strip() for t in recipient.split(",") if t.strip()]
        return _wa_send_bulk_messages(targets, message, delay_seconds, media_path)

    target_str = str(recipient).strip()
    if is_voice_note and media_path:
        ok, msg = _wa_audio_voice_message(target_str, media_path)
        return {"success": ok, "message": msg}
    if media_path:
        ok, msg = _wa_send_file(target_str, media_path, caption=message)
        return {"success": ok, "message": msg}
    ok, msg = _wa_send_message(target_str, message, typing_delay)
    return {"success": ok, "message": msg}


@mcp.tool()
def whatsapp_message_action(
    chat_jid: str,
    action: str,
    message_id: str,
    emoji: str = "👍",
    sender_jid: Optional[str] = None
) -> Dict[str, Any]:
    """Perform action on existing messages:
    action: 'delete' (revoke message for everyone), 'react' (react with emoji or '' to remove), 'mark_read' (mark message as read / blue ticks).
    """
    if action == "delete":
        return _wa_delete_message(chat_jid, message_id, sender_jid)
    elif action == "react":
        return _wa_react_to_message(chat_jid, message_id, emoji)
    elif action == "mark_read":
        return _wa_mark_as_read(chat_jid, message_id, sender_jid)
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


@mcp.tool()
def whatsapp_set_presence(chat_jid: str, is_typing: bool = True, is_recording: bool = False) -> Dict[str, Any]:
    """Broadcast live presence status ('typing', 'recording', or 'paused') in a WhatsApp chat."""
    return _wa_set_presence(chat_jid, is_typing, is_recording)


@mcp.tool()
def whatsapp_download_media(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Download photo, video, voice note, or document attachment from a WhatsApp message to local disk."""
    path = _wa_download_media(message_id, chat_jid)
    return {
        "success": bool(path),
        "file_path": path,
        "message_id": message_id,
        "chat_jid": chat_jid
    }


@mcp.tool()
def whatsapp_transcribe_voice(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Transcribe a WhatsApp voice note into text using Groq Whisper (multi-key round-robin rotation and RPM tracking). Also returns downloaded audio file path."""
    return _wa_transcribe_voice(message_id, chat_jid)


# =========================================================================
# 2. CHATS, HISTORY & CONTACT MANAGEMENT
# =========================================================================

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
    """Retrieve WhatsApp messages matching criteria with media_type tags and optional context."""
    return _wa_list_messages(
        after=after, before=before, chat_jid=chat_jid, query=query,
        limit=limit, page=page, include_context=include_context
    )


@mcp.tool()
def whatsapp_list_chats(
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active"
) -> List[Dict[str, Any]]:
    """List recent WhatsApp conversations (groups and DMs) sorted by activity."""
    return _wa_list_chats(query=query, limit=limit, page=page, include_last_message=include_last_message, sort_by=sort_by)


@mcp.tool()
def whatsapp_manage_contact(
    target: str,
    action: str = "get_info",
    include_last_message: bool = True
) -> Dict[str, Any]:
    """Inspect contact/chat metadata, search contacts, or block/unblock users.
    action: 'get_info' (full chat & last interaction metadata), 'search' (search contacts by name/phone), 'block', 'unblock'.
    """
    target = target.strip()
    if action == "search":
        return {"success": True, "results": _wa_search_contacts(target)}
    elif action in ["block", "unblock"]:
        return _wa_block_contact(target, action)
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


# =========================================================================
# 3. GROUP, COMMUNITY, NEWSLETTERS & SYSTEM STATUS
# =========================================================================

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
    """Unified group and community administration tool.
    action: 'create', 'get_info', 'get_invite_link', 'update_info' (name/topic/photo), 'add_members', 'remove_members', 'promote_admins', 'demote_admins', 'extract_contacts', 'ban_spammer', 'link_to_community'
    """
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
    elif action in ["add_members", "remove_members", "promote_admins", "demote_admins"]:
        act_map = {
            "add_members": "add",
            "remove_members": "remove",
            "promote_admins": "promote",
            "demote_admins": "demote"
        }
        return _wa_update_group_participants(group_jid, participants or [], act_map[action])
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
    else:
        return {"success": False, "error": f"Unknown action '{action}'"}


@mcp.tool()
def whatsapp_channels_and_status(
    action: str = "list_channels",
    message: Optional[str] = None,
    media_path: Optional[str] = None
) -> Dict[str, Any]:
    """Manage WhatsApp Newsletters (Channels) or post to WhatsApp Status (Stories).
    action: 'list_channels' (list followed/owned channels), 'post_status' (post announcement/photo to Status).
    """
    if action == "post_status":
        ok, msg = _wa_post_status(message or "", media_path)
        return {"success": ok, "message": msg}
    return _wa_list_channels()


@mcp.tool()
def whatsapp_get_status(webhook_url: Optional[str] = None) -> Dict[str, Any]:
    """Inspect WhatsApp bridge connection state, configure/inspect event webhook URL, and view Groq transcriber pool health."""
    auth = _wa_get_auth_status()
    webhook = _wa_set_webhook_url(webhook_url)
    pool = _wa_get_transcriber_pool_status()
    return {
        "success": True,
        "bridge_auth": auth,
        "webhook": webhook,
        "speech_to_text_pool": pool
    }


if __name__ == "__main__":
    mcp.run()