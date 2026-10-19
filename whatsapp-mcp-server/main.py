from typing import List, Dict, Any, Optional
try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("whatsapp")
except (ImportError, ModuleNotFoundError):
    from mcp.server.mcpserver import MCPServer
    mcp = MCPServer("whatsapp")

from whatsapp import (
    search_contacts as whatsapp_search_contacts,
    list_messages as whatsapp_list_messages,
    list_chats as whatsapp_list_chats,
    get_chat as whatsapp_get_chat,
    get_direct_chat_by_contact as whatsapp_get_direct_chat_by_contact,
    get_contact_chats as whatsapp_get_contact_chats,
    get_last_interaction as whatsapp_get_last_interaction,
    get_message_context as whatsapp_get_message_context,
    send_message as whatsapp_send_message,
    send_file as whatsapp_send_file,
    send_audio_message as whatsapp_audio_voice_message,
    download_media as whatsapp_download_media,
    mark_as_read as whatsapp_mark_as_read,
    get_group_info as whatsapp_get_group_info,
    create_group as whatsapp_create_group,
    get_group_invite_link as whatsapp_get_group_invite_link,
    set_group_name as whatsapp_set_group_name,
    set_group_topic as whatsapp_set_group_topic,
    set_group_photo as whatsapp_set_group_photo,
    update_group_participants as whatsapp_update_group_participants,
    link_group_to_community as whatsapp_link_group_to_community,
    extract_group_contacts as whatsapp_extract_group_contacts,
    delete_message as whatsapp_delete_message,
    block_contact as whatsapp_block_contact,
    ban_and_clean_spammer as whatsapp_ban_and_clean_spammer,
    react_to_message as whatsapp_react_to_message,
    set_presence as whatsapp_set_presence,
    list_channels as whatsapp_list_channels,
    post_status as whatsapp_post_status,
    send_bulk_messages as whatsapp_send_bulk_messages,
    get_auth_status as whatsapp_get_auth_status,
    set_webhook_url as whatsapp_set_webhook_url,
    transcribe_voice as whatsapp_transcribe_voice,
)

@mcp.tool()
def search_contacts(query: str) -> List[Dict[str, Any]]:
    """Search WhatsApp contacts by name or phone number.
    
    Args:
        query: Search term to match against contact names or phone numbers
    """
    contacts = whatsapp_search_contacts(query)
    return contacts

@mcp.tool()
def list_messages(
    after: Optional[str] = None,
    before: Optional[str] = None,
    sender_phone_number: Optional[str] = None,
    chat_jid: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_context: bool = True,
    context_before: int = 1,
    context_after: int = 1
) -> List[Dict[str, Any]]:
    """Get WhatsApp messages matching specified criteria with optional context.
    
    Args:
        after: Optional ISO-8601 formatted string to only return messages after this date
        before: Optional ISO-8601 formatted string to only return messages before this date
        sender_phone_number: Optional phone number to filter messages by sender
        chat_jid: Optional chat JID to filter messages by chat
        query: Optional search term to filter messages by content
        limit: Maximum number of messages to return (default 20)
        page: Page number for pagination (default 0)
        include_context: Whether to include messages before and after matches (default True)
        context_before: Number of messages to include before each match (default 1)
        context_after: Number of messages to include after each match (default 1)
    """
    messages = whatsapp_list_messages(
        after=after,
        before=before,
        sender_phone_number=sender_phone_number,
        chat_jid=chat_jid,
        query=query,
        limit=limit,
        page=page,
        include_context=include_context,
        context_before=context_before,
        context_after=context_after
    )
    return messages

@mcp.tool()
def list_chats(
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active"
) -> List[Dict[str, Any]]:
    """Get WhatsApp chats matching specified criteria.
    
    Args:
        query: Optional search term to filter chats by name or JID
        limit: Maximum number of chats to return (default 20)
        page: Page number for pagination (default 0)
        include_last_message: Whether to include the last message in each chat (default True)
        sort_by: Field to sort results by, either "last_active" or "name" (default "last_active")
    """
    chats = whatsapp_list_chats(
        query=query,
        limit=limit,
        page=page,
        include_last_message=include_last_message,
        sort_by=sort_by
    )
    return chats

@mcp.tool()
def get_chat(chat_jid: str, include_last_message: bool = True) -> Dict[str, Any]:
    """Get WhatsApp chat metadata by JID.
    
    Args:
        chat_jid: The JID of the chat to retrieve
        include_last_message: Whether to include the last message (default True)
    """
    chat = whatsapp_get_chat(chat_jid, include_last_message)
    return chat

@mcp.tool()
def get_direct_chat_by_contact(sender_phone_number: str) -> Dict[str, Any]:
    """Get WhatsApp chat metadata by sender phone number.
    
    Args:
        sender_phone_number: The phone number to search for
    """
    chat = whatsapp_get_direct_chat_by_contact(sender_phone_number)
    return chat

@mcp.tool()
def get_contact_chats(jid: str, limit: int = 20, page: int = 0) -> List[Dict[str, Any]]:
    """Get all WhatsApp chats involving the contact.
    
    Args:
        jid: The contact's JID to search for
        limit: Maximum number of chats to return (default 20)
        page: Page number for pagination (default 0)
    """
    chats = whatsapp_get_contact_chats(jid, limit, page)
    return chats

@mcp.tool()
def get_last_interaction(jid: str) -> str:
    """Get most recent WhatsApp message involving the contact.
    
    Args:
        jid: The JID of the contact to search for
    """
    message = whatsapp_get_last_interaction(jid)
    return message

@mcp.tool()
def get_message_context(
    message_id: str,
    before: int = 5,
    after: int = 5
) -> Dict[str, Any]:
    """Get context around a specific WhatsApp message.
    
    Args:
        message_id: The ID of the message to get context for
        before: Number of messages to include before the target message (default 5)
        after: Number of messages to include after the target message (default 5)
    """
    context = whatsapp_get_message_context(message_id, before, after)
    return context

@mcp.tool()
def send_message(
    recipient: str,
    message: str,
    typing_delay: Optional[float] = None
) -> Dict[str, Any]:
    """Send a WhatsApp message to a person or group with human typing simulation.

    Args:
        recipient: The recipient - either a phone number with country code but no + or other symbols,
                 or a JID (e.g., "123456789@s.whatsapp.net" or a group JID like "123456789@g.us").
        message: The message text to send.
        typing_delay: Optional delay in seconds simulating human typing (default: random 10-20s). Pass 0 for instant send.
    
    Returns:
        A dictionary containing success status and a status message
    """
    # Validate input
    if not recipient:
        return {
            "success": False,
            "message": "Recipient must be provided"
        }
    
    # Call the whatsapp_send_message function with typing_delay
    success, status_message = whatsapp_send_message(recipient, message, typing_delay)
    return {
        "success": success,
        "message": status_message
    }

@mcp.tool()
def send_file(recipient: str, media_path: str, caption: str = "") -> Dict[str, Any]:
    """Send a file such as a picture, raw audio, video or document with an optional text caption via WhatsApp.
    
    Args:
        recipient: The recipient phone number or JID (e.g., '123456789@s.whatsapp.net' or group '123456789@g.us').
        media_path: Absolute or relative path to the media file to send.
        caption: Optional message caption text to accompany the image, video, or document.
    
    Returns:
        A dictionary containing success status and a status message.
    """
    success, status_message = whatsapp_send_file(recipient, media_path, caption)
    return {
        "success": success,
        "message": status_message
    }

@mcp.tool()
def send_audio_message(recipient: str, media_path: str) -> Dict[str, Any]:
    """Send any audio file as a WhatsApp audio message to the specified recipient. For group messages use the JID. If it errors due to ffmpeg not being installed, use send_file instead.
    
    Args:
        recipient: The recipient - either a phone number with country code but no + or other symbols,
                 or a JID (e.g., "123456789@s.whatsapp.net" or a group JID like "123456789@g.us")
        media_path: The absolute path to the audio file to send (will be converted to Opus .ogg if it's not a .ogg file)
    
    Returns:
        A dictionary containing success status and a status message
    """
    success, status_message = whatsapp_audio_voice_message(recipient, media_path)
    return {
        "success": success,
        "message": status_message
    }

@mcp.tool()
def download_media(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Download media from a WhatsApp message and get the local file path.
    
    Args:
        message_id: The ID of the message containing the media
        chat_jid: The JID of the chat containing the message
    
    Returns:
        A dictionary containing success status, a status message, and the file path if successful
    """
    file_path = whatsapp_download_media(message_id, chat_jid)
    
    if file_path:
        return {
            "success": True,
            "message": "Media downloaded successfully",
            "file_path": file_path
        }
    else:
        return {
            "success": False,
            "message": "Failed to download media"
        }

@mcp.tool()
def mark_as_read(chat_jid: str, message_id: str, sender: Optional[str] = None) -> Dict[str, Any]:
    """Mark a message as read in WhatsApp, sending read receipts (double blue ticks).
    
    Args:
        chat_jid: The JID of the chat containing the message (e.g. '1234567890@s.whatsapp.net' or group JID).
        message_id: The ID of the message to mark as read.
        sender: Optional sender JID for group messages.
    """
    success, status_message = whatsapp_mark_as_read(chat_jid, message_id, sender)
    return {
        "success": success,
        "message": status_message
    }

@mcp.tool()
def get_group_info(group_jid: str) -> Dict[str, Any]:
    """Get metadata and list of all participants, admins, and phone numbers for a WhatsApp group."""
    return whatsapp_get_group_info(group_jid)

@mcp.tool()
def create_group(name: str, participants: Optional[List[str]] = None, is_community: bool = False) -> Dict[str, Any]:
    """Create a new WhatsApp Group or Community with initial participants."""
    return whatsapp_create_group(name, participants, is_community)

@mcp.tool()
def get_group_invite_link(group_jid: str, reset: bool = False) -> Dict[str, Any]:
    """Retrieve or reset the official WhatsApp invite link (https://chat.whatsapp.com/...) for a group."""
    return whatsapp_get_group_invite_link(group_jid, reset)

@mcp.tool()
def set_group_name(group_jid: str, name: str) -> Dict[str, Any]:
    """Rename or update the title/subject of a WhatsApp group."""
    return whatsapp_set_group_name(group_jid, name)

@mcp.tool()
def set_group_topic(group_jid: str, topic: str) -> Dict[str, Any]:
    """Update the description/topic of a WhatsApp group."""
    return whatsapp_set_group_topic(group_jid, topic)

@mcp.tool()
def set_group_photo(group_jid: str, photo_path: Optional[str] = None, photo_base64: Optional[str] = None) -> Dict[str, Any]:
    """Update the group icon/avatar with a new picture, or remove it."""
    return whatsapp_set_group_photo(group_jid, photo_path, photo_base64)

@mcp.tool()
def update_group_participants(group_jid: str, participants: List[str], action: str = "add") -> Dict[str, Any]:
    """Add, remove, promote to admin, or demote participants in a WhatsApp group."""
    return whatsapp_update_group_participants(group_jid, participants, action)

@mcp.tool()
def link_group_to_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """Link an existing group into a WhatsApp Community parent."""
    return whatsapp_link_group_to_community(community_jid, group_jid)

@mcp.tool()
def extract_group_contacts(group_jid: str, include_admins_only: bool = False) -> Dict[str, Any]:
    """Extract and clean all contact phone numbers from a WhatsApp group."""
    return whatsapp_extract_group_contacts(group_jid, include_admins_only)

@mcp.tool()
def delete_message(chat_jid: str, message_id: str, sender_jid: Optional[str] = None) -> Dict[str, Any]:
    """Revoke / delete a message for everyone in a WhatsApp group, channel, or direct chat."""
    return whatsapp_delete_message(chat_jid, message_id, sender_jid)

@mcp.tool()
def block_contact(jid: str, action: str = "block") -> Dict[str, Any]:
    """Block or unblock a WhatsApp contact."""
    return whatsapp_block_contact(jid, action)

@mcp.tool()
def ban_and_clean_spammer(group_jid: str, spammer_jid: str, message_id: Optional[str] = None, block: bool = True) -> Dict[str, Any]:
    """1-Click Moderation: Delete message for everyone, kick spammer from group, and block them."""
    return whatsapp_ban_and_clean_spammer(group_jid, spammer_jid, message_id, block)

@mcp.tool()
def react_to_message(chat_jid: str, message_id: str, emoji: str = "👍") -> Dict[str, Any]:
    """React with emoji (or remove emoji with '') to any WhatsApp message."""
    return whatsapp_react_to_message(chat_jid, message_id, emoji)

@mcp.tool()
def set_presence(chat_jid: str, is_typing: bool = True, is_recording: bool = False) -> Dict[str, Any]:
    """Set live presence status ('typing', 'recording', or 'paused') in WhatsApp chat."""
    return whatsapp_set_presence(chat_jid, is_typing, is_recording)

@mcp.tool()
def list_channels() -> Dict[str, Any]:
    """List WhatsApp Channels / Newsletters the account owns or follows."""
    return whatsapp_list_channels()

@mcp.tool()
def post_status(message: str, media_path: Optional[str] = None) -> Dict[str, Any]:
    """Post an announcement or photo to WhatsApp Status (Stories)."""
    success, msg = whatsapp_post_status(message, media_path)
    return {"success": success, "message": msg}

@mcp.tool()
def send_bulk_messages(targets: List[str], message: str, delay_seconds: float = 2.0, media_path: Optional[str] = None) -> Dict[str, Any]:
    """Send bulk messages to multiple WhatsApp recipients with safe spacing."""
    return whatsapp_send_bulk_messages(targets, message, delay_seconds, media_path)

@mcp.tool()
def get_auth_status() -> Dict[str, Any]:
    """Check WhatsApp bridge connection and login authentication status."""
    return whatsapp_get_auth_status()

@mcp.tool()
def set_webhook_url(webhook_url: Optional[str] = None) -> Dict[str, Any]:
    """Configure or retrieve the real-time event webhook URL for WhatsApp incoming messages and status updates."""
    return whatsapp_set_webhook_url(webhook_url)

@mcp.tool()
def transcribe_voice(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Transcribe a WhatsApp voice note or audio file into text using Groq Whisper with round-robin multi-key pool."""
    return whatsapp_transcribe_voice(message_id, chat_jid)

if __name__ == "__main__":
    # Initialize and run the server
    mcp.run()


