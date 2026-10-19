import asyncio
from typing import Optional, List, Dict, Any
from mcp.server.fastmcp import FastMCP

from tools.messaging import (
    send_message as _send_msg,
    forward_messages as _forward_msg,
    delete_messages as _delete_msg,
    get_history as _get_hist,
    search_messages as _search_msg,
    mark_as_read as _mark_read
)
from tools.dialogs import (
    list_dialogs as _list_dialogs,
    get_chat_info as _get_chat_info
)
from tools.groups import (
    create_group as _create_group,
    add_participants as _add_participants,
    get_invite_link as _get_invite_link
)
from tools.contacts import (
    search_contacts as _search_contacts,
    get_me as _get_me
)

# Initialize FastMCP server dedicated to Telegram
mcp = FastMCP("telegram")

@mcp.tool()
async def telegram_send_message(
    target: str,
    text: str,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Send a message on Telegram to a @username, phone number, chat ID, or group.
    
    Args:
        target: Recipient @username, phone number (+91...), or numeric chat/channel ID.
        text: Message content (Markdown or plain text).
        reply_to_msg_id: Optional message ID to reply directly to.
        topic_id: Optional topic ID if sending to a forum supergroup.
        account: Account identifier (e.g. 'default', 'account_1', 'account_2').
    """
    return await _send_msg(target, text, reply_to_msg_id, topic_id, account)

@mcp.tool()
async def telegram_list_dialogs(
    limit: int = 30,
    account: str = "default"
) -> Dict[str, Any]:
    """List recent Telegram chats, groups, channels, and direct messages.
    
    Args:
        limit: Maximum number of recent dialogs to retrieve (default 30).
        account: Account identifier.
    """
    return await _list_dialogs(limit, account)

@mcp.tool()
async def telegram_get_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    account: str = "default"
) -> Dict[str, Any]:
    """Retrieve message history from a Telegram chat, group, or channel.
    
    Args:
        chat_id: @username or numeric chat ID.
        limit: Number of recent messages to return (default 20).
        offset_id: Message ID offset for pagination.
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
    """Search for messages containing specific text within a Telegram chat.
    
    Args:
        chat_id: @username or numeric chat ID.
        query: Search term or keyword.
        limit: Maximum results to return (default 20).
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
        from_chat: Origin chat ID or @username.
        message_ids: List of message IDs to forward.
        to_chat: Destination chat ID or @username.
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
    """Delete messages in a Telegram chat (optionally revoking for everyone).
    
    Args:
        chat_id: Chat ID or @username.
        message_ids: List of message IDs to delete.
        revoke: If true, deletes message for everyone; false deletes only for account.
        account: Account identifier.
    """
    return await _delete_msg(chat_id, message_ids, revoke, account)

@mcp.tool()
async def telegram_get_chat_info(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Fetch metadata and details about a Telegram chat, user, group, or channel.
    
    Args:
        chat_id: @username or numeric chat ID.
        account: Account identifier.
    """
    return await _get_chat_info(chat_id, account)

@mcp.tool()
async def telegram_create_group(
    title: str,
    users: List[str],
    account: str = "default"
) -> Dict[str, Any]:
    """Create a new Telegram supergroup and invite participants.
    
    Args:
        title: Title of the new group.
        users: List of @usernames or phone numbers to invite.
        account: Account identifier.
    """
    return await _create_group(title, users, account)

@mcp.tool()
async def telegram_add_participants(
    chat_id: str,
    users: List[str],
    account: str = "default"
) -> Dict[str, Any]:
    """Add users to an existing Telegram group or channel.
    
    Args:
        chat_id: Target group/channel ID.
        users: List of @usernames or phone numbers to add.
        account: Account identifier.
    """
    return await _add_participants(chat_id, users, account)

@mcp.tool()
async def telegram_get_invite_link(
    chat_id: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Generate or retrieve the invite link for a Telegram group or channel.
    
    Args:
        chat_id: Target group/channel ID.
        account: Account identifier.
    """
    return await _get_invite_link(chat_id, account)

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

if __name__ == "__main__":
    mcp.run()
