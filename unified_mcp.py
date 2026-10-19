"""
Unified Messaging MCP Server (WhatsApp + Telegram)
Exposes both WhatsApp tools and Telegram tools under clean, unambiguous prefixes:
- whatsapp_* : Tools for personal/business WhatsApp communication
- telegram_* : Tools for Telegram 1-on-1, groups, and channels
"""
import os
import sys

# Ensure both modules can be imported
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "whatsapp-mcp-server"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "telegram-mcp-server"))

from mcp.server.fastmcp import FastMCP

# Initialize FastMCP unified server
mcp = FastMCP("unified-messaging-hub")

# Import and attach Telegram tools
from telegram_mcp_server.main import (
    telegram_send_message,
    telegram_list_dialogs,
    telegram_get_history,
    telegram_search_messages,
    telegram_forward_messages,
    telegram_delete_messages,
    telegram_get_chat_info,
    telegram_create_group,
    telegram_add_participants,
    telegram_get_invite_link,
    telegram_search_contacts,
    telegram_get_me
)

# Register telegram tools
mcp.add_tool(telegram_send_message)
mcp.add_tool(telegram_list_dialogs)
mcp.add_tool(telegram_get_history)
mcp.add_tool(telegram_search_messages)
mcp.add_tool(telegram_forward_messages)
mcp.add_tool(telegram_delete_messages)
mcp.add_tool(telegram_get_chat_info)
mcp.add_tool(telegram_create_group)
mcp.add_tool(telegram_add_participants)
mcp.add_tool(telegram_get_invite_link)
mcp.add_tool(telegram_search_contacts)
mcp.add_tool(telegram_get_me)

# Import and attach WhatsApp tools with explicit whatsapp_ prefixes
from whatsapp import (
    search_contacts as _wa_search_contacts,
    list_messages as _wa_list_messages,
    list_chats as _wa_list_chats,
    get_chat as _wa_get_chat,
    send_message as _wa_send_message,
    send_file as _wa_send_file,
    send_audio_message as _wa_send_audio,
    download_media as _wa_download_media
)

@mcp.tool()
def whatsapp_send_message(recipient: str, message: str):
    """Send a message on WhatsApp to a phone number or JID."""
    return _wa_send_message(recipient, message)

@mcp.tool()
def whatsapp_list_chats(limit: int = 20, page: int = 0):
    """List recent WhatsApp chats with contacts and groups."""
    return _wa_list_chats(limit=limit, page=page)

@mcp.tool()
def whatsapp_list_messages(chat_jid: str = None, query: str = None, limit: int = 20):
    """List or search WhatsApp messages in message database."""
    return _wa_list_messages(chat_jid=chat_jid, query=query, limit=limit)

@mcp.tool()
def whatsapp_search_contacts(query: str):
    """Search WhatsApp contacts by name or phone number."""
    return _wa_search_contacts(query)

@mcp.tool()
def whatsapp_send_file(recipient: str, media_path: str):
    """Send a file or document over WhatsApp."""
    return _wa_send_file(recipient, media_path)

if __name__ == "__main__":
    mcp.run()
