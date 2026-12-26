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

    # Resolve specific API ID/Hash for account 2 if provided
    api_id = config.TELEGRAM_API_ID
    api_hash = config.TELEGRAM_API_HASH
    if key in ("account_2", "secondary", "rihan"):
        if getattr(config, "TELEGRAM_API_ID_2", 0) and getattr(config, "TELEGRAM_API_HASH_2", None):
            api_id = config.TELEGRAM_API_ID_2
            api_hash = config.TELEGRAM_API_HASH_2

    session = get_session_for_account(key)
    client = TelegramClient(session, api_id, api_hash)
    await client.connect()
    
    if not await client.is_user_authorized():
        logger.warning(f"Telegram account '{key}' is connected but not authorized. Checking secondary fallback...")
        if key in ("default", "account_1", "primary"):
            try:
                acc2_session = get_session_for_account("account_2")
                acc2_id = getattr(config, "TELEGRAM_API_ID_2", None) or api_id
                acc2_hash = getattr(config, "TELEGRAM_API_HASH_2", None) or api_hash
                acc2_client = TelegramClient(acc2_session, acc2_id, acc2_hash)
                await acc2_client.connect()
                if await acc2_client.is_user_authorized():
                    logger.info("Auto-fallback to authorized Telegram account #2 (rihan_session)")
                    _CLIENTS[key] = acc2_client
                    return acc2_client
            except Exception as e:
                logger.debug("Secondary account fallback check error: %s", e)

    _CLIENTS[key] = client

    # Attach 24/7 real-time message auto-save listener into SQLite
    try:
        from message_store import attach_realtime_listener
        attach_realtime_listener(client, key)
    except Exception as me:
        logger.debug("Could not attach SQLite listener: %s", me)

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


async def start_all_background_listeners():
    """Initializes and connects all configured accounts to enable 24/7 background SQLite auto-save."""
    accounts = ["default"]
    if getattr(config, "TELEGRAM_SESSION_NAME_2", None) or getattr(config, "TELEGRAM_SESSION_STRING_2", None):
        accounts.append("account_2")

    for acc in accounts:
        try:
            await get_client(acc)
            logger.info("Initialized 24/7 SQLite auto-save listener for account: %s", acc)
        except Exception as e:
            logger.debug("Background listener initialization skipped for account %s: %s", acc, e)

