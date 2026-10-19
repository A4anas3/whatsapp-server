"""
Interactive CLI script to log in to Telegram for telegram-mcp-server.
Generates and authorizes the Telethon .session file in store/telegram/.

Usage:
    python login.py
    python login.py --account account_1 --phone +919876543210
    python login.py --account account_2
"""
import os
import sys
import argparse
import asyncio
from pathlib import Path
from telethon import TelegramClient

# Add local directory to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
import config

async def main():
    parser = argparse.ArgumentParser(description="Authenticate Telegram Account for MCP Server")
    parser.add_argument("--account", type=str, default="account_1", help="Account key: 'account_1' (default), 'account_2', or session name")
    parser.add_argument("--phone", type=str, default=None, help="International phone number (e.g. +919876543210)")
    parser.add_argument("--api-id", type=int, default=None, help="Telegram API ID (defaults to config or preset)")
    parser.add_argument("--api-hash", type=str, default=None, help="Telegram API Hash (defaults to config or preset)")
    args = parser.parse_args()

    account = args.account.strip().lower()
    
    # 1. Resolve API credentials
    api_id = args.api_id or config.TELEGRAM_API_ID
    api_hash = args.api_hash or config.TELEGRAM_API_HASH

    # Built-in fallbacks if not configured in .env
    if not api_id or not api_hash:
        if account in ("account_2", "secondary", "rihan"):
            api_id = api_id or 39529610
            api_hash = api_hash or "15cf65977f2c8cade155908ad88694f5"
        else:
            api_id = api_id or 38219413
            api_hash = api_hash or "f1619a64db865ab8cc500f6cc620e548"

    # 2. Resolve session name and file path
    session_dir = config.TELEGRAM_SESSION_DIR
    os.makedirs(session_dir, exist_ok=True)

    if account in ("default", "account_1", "primary"):
        session_name = config.TELEGRAM_SESSION_NAME or "agent_session"
    elif account in ("account_2", "secondary", "rihan"):
        session_name = config.TELEGRAM_SESSION_NAME_2 or "rihan_session"
    else:
        session_name = account

    if session_name.endswith(".session"):
        session_name = session_name[:-8]

    session_path = os.path.join(session_dir, session_name)

    print("=" * 60)
    print(f" 📱 Telegram Interactive Login for: [{account}]")
    print(f" Session file will be saved to: {session_path}.session")
    print("=" * 60)

    client = TelegramClient(session_path, int(api_id), str(api_hash))
    await client.connect()

    if await client.is_user_authorized():
        me = await client.get_me()
        print(f"\n✅ Account is ALREADY authorized!")
        print(f"   Name:     {me.first_name} {me.last_name or ''}")
        print(f"   Username: @{me.username or 'No Username'}")
        print(f"   Phone:    +{me.phone}")
        print(f"   User ID:  {me.id}\n")
        await client.disconnect()
        return

    print("\nStarting authorization handshake...")
    print("Telethon will now prompt for your Phone Number and the OTP code.")
    print("Check your official Telegram app (phone or desktop) for the login code.\n")

    await client.start(phone=args.phone)

    me = await client.get_me()
    print("\n" + "=" * 60)
    print("✅ SUCCESS! Telegram session created and authorized.")
    print(f"   Name:     {me.first_name} {me.last_name or ''}")
    print(f"   Username: @{me.username or 'No Username'}")
    print(f"   Phone:    +{me.phone}")
    print(f"   User ID:  {me.id}")
    print(f"   Session:  {session_path}.session")
    print("=" * 60 + "\n")

    await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
