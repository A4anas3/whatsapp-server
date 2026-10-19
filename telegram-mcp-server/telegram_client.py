import os
import re
import logging
from typing import Dict, Any, Optional
from telethon import TelegramClient
from telethon.sessions import StringSession
import config

logger = logging.getLogger("telegram_mcp")
_CLIENTS: Dict[str, TelegramClient] = {}

def get_session_for_account(account: str = "default"):
    clean = (account or "default").strip().lower()
    session_dir = config.TELEGRAM_SESSION_DIR

    # String session override
    if clean in ("default", "account_1", "primary"):
        if config.TELEGRAM_SESSION_STRING:
            return StringSession(config.TELEGRAM_SESSION_STRING)
        name = config.TELEGRAM_SESSION_NAME
        # check if .session extension already included
        if name.endswith(".session"):
            name = name[:-8]
        return os.path.join(session_dir, name)
    elif clean in ("account_2", "secondary", "rihan"):
        if config.TELEGRAM_SESSION_STRING_2:
            return StringSession(config.TELEGRAM_SESSION_STRING_2)
        name = config.TELEGRAM_SESSION_NAME_2 or "account_2"
        if name.endswith(".session"):
            name = name[:-8]
        return os.path.join(session_dir, name)
    else:
        # direct named session file
        name = clean
        if name.endswith(".session"):
            name = name[:-8]
        return os.path.join(session_dir, name)

async def get_client(account: str = "default") -> TelegramClient:
    key = (account or "default").strip().lower()
    if key in _CLIENTS and _CLIENTS[key].is_connected():
        return _CLIENTS[key]

    if not config.TELEGRAM_API_ID or not config.TELEGRAM_API_HASH:
        raise ValueError(
            "TELEGRAM_API_ID and TELEGRAM_API_HASH must be configured in environment or .env file."
        )

    session = get_session_for_account(key)
    client = TelegramClient(session, config.TELEGRAM_API_ID, config.TELEGRAM_API_HASH)
    await client.connect()
    
    if not await client.is_user_authorized():
        logger.warning(f"Telegram account '{key}' is connected but not authorized. Login required.")

    _CLIENTS[key] = client
    return client

async def resolve_entity(client: TelegramClient, target: str):
    clean = str(target).strip()
    if not clean:
        raise ValueError("Target entity cannot be empty.")
    
    # Handle numeric ID (e.g. -100123456789 or 123456789)
    if clean.startswith("-") or clean.isdigit():
        try:
            return await client.get_entity(int(clean))
        except Exception:
            pass
            
    # Remove leading @ if present
    if clean.startswith("@"):
        clean_user = clean[1:]
    else:
        clean_user = clean

    return await client.get_entity(clean_user)
