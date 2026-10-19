"""
Unified Messaging MCP Server (WhatsApp + Telegram)
Exposes both WhatsApp tools and Telegram tools under clean, unambiguous prefixes:
- whatsapp_* : Full suite of tools for WhatsApp communication and local message store
- telegram_* : Full suite of tools for Telegram MTProto 1-on-1, channels, groups, and bot management
"""
import os
import sys
import importlib.util
from typing import Optional, List, Dict, Any

# Ensure sub-server paths are in sys.path
wa_dir = os.path.join(os.path.dirname(__file__), "whatsapp-mcp-server")
tg_dir = os.path.join(os.path.dirname(__file__), "telegram-mcp-server")

if wa_dir not in sys.path:
    sys.path.insert(0, wa_dir)
if tg_dir not in sys.path:
    sys.path.insert(0, tg_dir)

try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("unified-messaging-hub")
except (ImportError, ModuleNotFoundError):
    from mcp.server.mcpserver import MCPServer
    mcp = MCPServer("unified-messaging-hub")

# -------------------------------------------------------------
# 1. Telegram Tools (29 Tools via telegram-mcp-server)
# -------------------------------------------------------------
spec_tg = importlib.util.spec_from_file_location("tg_main", os.path.join(tg_dir, "main.py"))
tg_main = importlib.util.module_from_spec(spec_tg)
sys.modules["tg_main"] = tg_main
spec_tg.loader.exec_module(tg_main)

# Register all 29 tools from telegram MCP server
for tool_obj in tg_main.mcp._tool_manager._tools.values():
    mcp.add_tool(tool_obj.fn)

# -------------------------------------------------------------
# 2. WhatsApp Tools (12 Tools via whatsapp-mcp-server)
# -------------------------------------------------------------
from whatsapp import (
    search_contacts as _wa_search_contacts,
    list_messages as _wa_list_messages,
    list_chats as _wa_list_chats,
    get_chat as _wa_get_chat,
    get_direct_chat_by_contact as _wa_get_direct_chat_by_contact,
    get_contact_chats as _wa_get_contact_chats,
    get_last_interaction as _wa_get_last_interaction,
    get_message_context as _wa_get_message_context,
    send_message as _wa_send_message,
    send_file as _wa_send_file,
    send_audio_message as _wa_send_audio,
    download_media as _wa_download_media,
    mark_as_read as _wa_mark_read
)

@mcp.tool()
def whatsapp_search_contacts(query: str) -> List[Dict[str, Any]]:
    """Search WhatsApp contacts by name or phone number."""
    return _wa_search_contacts(query)

@mcp.tool()
def whatsapp_list_messages(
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
    """Get WhatsApp messages matching specified criteria with optional context."""
    return _wa_list_messages(
        after=after, before=before, sender_phone_number=sender_phone_number,
        chat_jid=chat_jid, query=query, limit=limit, page=page,
        include_context=include_context, context_before=context_before, context_after=context_after
    )

@mcp.tool()
def whatsapp_list_chats(
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active"
) -> List[Dict[str, Any]]:
    """Get WhatsApp chats matching specified criteria."""
    return _wa_list_chats(
        query=query, limit=limit, page=page,
        include_last_message=include_last_message, sort_by=sort_by
    )

@mcp.tool()
def whatsapp_get_chat(chat_jid: str, include_last_message: bool = True) -> Dict[str, Any]:
    """Get WhatsApp chat metadata by JID."""
    return _wa_get_chat(chat_jid, include_last_message)

@mcp.tool()
def whatsapp_get_direct_chat_by_contact(sender_phone_number: str) -> Dict[str, Any]:
    """Get WhatsApp chat metadata by sender phone number."""
    return _wa_get_direct_chat_by_contact(sender_phone_number)

@mcp.tool()
def whatsapp_get_contact_chats(jid: str, limit: int = 20, page: int = 0) -> List[Dict[str, Any]]:
    """Get all WhatsApp chats involving the contact."""
    return _wa_get_contact_chats(jid, limit, page)

@mcp.tool()
def whatsapp_get_last_interaction(jid: str) -> str:
    """Get most recent WhatsApp message involving the contact."""
    return _wa_get_last_interaction(jid)

@mcp.tool()
def whatsapp_get_message_context(
    message_id: str,
    before: int = 5,
    after: int = 5
) -> Dict[str, Any]:
    """Get context around a specific WhatsApp message."""
    return _wa_get_message_context(message_id, before, after)

@mcp.tool()
def whatsapp_send_message(
    recipient: str,
    message: str,
    typing_delay: Optional[float] = None
) -> Dict[str, Any]:
    """Send a WhatsApp message to a person or group with human typing simulation (default: random 10-20s)."""
    if not recipient:
        return {"success": False, "message": "Recipient must be provided"}
    success, status_message = _wa_send_message(recipient, message, typing_delay)
    return {"success": success, "message": status_message}

@mcp.tool()
def whatsapp_send_file(recipient: str, media_path: str) -> Dict[str, Any]:
    """Send a file such as a picture, raw audio, video or document via WhatsApp."""
    success, status_message = _wa_send_file(recipient, media_path)
    return {"success": success, "message": status_message}

@mcp.tool()
def whatsapp_send_audio_message(recipient: str, media_path: str) -> Dict[str, Any]:
    """Send any audio file as a WhatsApp audio message to the specified recipient."""
    success, status_message = _wa_send_audio(recipient, media_path)
    return {"success": success, "message": status_message}

@mcp.tool()
def whatsapp_download_media(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Download media from a WhatsApp message and get the local file path."""
    file_path = _wa_download_media(message_id, chat_jid)
    if file_path:
        return {"success": True, "message": "Media downloaded successfully", "file_path": file_path}
    else:
        return {"success": False, "message": "Failed to download media"}

@mcp.tool()
def whatsapp_mark_read(chat_jid: str, message_id: str, sender: Optional[str] = None) -> Dict[str, Any]:
    """Mark a message as read in WhatsApp, triggering double blue ticks for the sender."""
    success, status_message = _wa_mark_read(chat_jid, message_id, sender)
    return {"success": success, "message": status_message}

if __name__ == "__main__":
    mcp.run()

