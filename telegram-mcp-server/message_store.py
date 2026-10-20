"""
SQLite Message & Conversation Store for Telegram MCP Server.
Automatically persists all incoming and outgoing messages in real-time,
enabling instant local search, offline context, and avoiding Telegram cloud FloodWait rate-limits.
"""
import os
import time
import sqlite3
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from telethon import events, TelegramClient

import config

logger = logging.getLogger("telegram_message_store")

DB_DIR = getattr(config, "TELEGRAM_SESSION_DIR", None) or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "store", "telegram"
)
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "messages.db")

_ATTACHED_CLIENTS = set()
_LAST_CLEANUP_TIME = 0.0
CLEANUP_INTERVAL_SECONDS = 3600 * 6  # Run automatic retention purge every 6 hours


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def cleanup_old_messages(days: Optional[int] = None) -> int:
    """
    Deletes messages older than the specified retention window (default: 30 days / 1 month).
    Also prunes inactive chat records that have no messages left.
    Returns the number of deleted records.
    """
    if days is None:
        days = getattr(config, "TELEGRAM_MESSAGE_RETENTION_DAYS", 30)

    if days <= 0:
        return 0  # Retention disabled if 0 or negative

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    cutoff_iso = cutoff.isoformat()

    try:
        with _get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM telegram_messages WHERE timestamp < ?",
                (cutoff_iso,)
            )
            deleted_count = cursor.rowcount

            # Clean up chats that have no messages remaining
            conn.execute("""
                DELETE FROM telegram_chats
                WHERE (chat_id, account) NOT IN (
                    SELECT DISTINCT chat_id, account FROM telegram_messages
                )
            """)
            conn.commit()

            if deleted_count > 0:
                logger.info(
                    "🧹 Retention purge: deleted %d Telegram messages older than %d days (cutoff: %s)",
                    deleted_count, days, cutoff_iso
                )
            return deleted_count
    except Exception as e:
        logger.warning("Error running message retention cleanup: %s", e)
        return 0


def maybe_run_periodic_cleanup():
    """Runs retention cleanup if interval (6 hours) has elapsed."""
    global _LAST_CLEANUP_TIME
    now = time.time()
    if now - _LAST_CLEANUP_TIME >= CLEANUP_INTERVAL_SECONDS:
        _LAST_CLEANUP_TIME = now
        cleanup_old_messages()


def init_db():
    """Initializes the SQLite schema for chats and messages and runs initial cleanup."""
    with _get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS telegram_chats (
                chat_id TEXT,
                account TEXT,
                title TEXT,
                username TEXT,
                chat_type TEXT,
                last_message_time TIMESTAMP,
                PRIMARY KEY (chat_id, account)
            );
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS telegram_messages (
                id INTEGER,
                chat_id TEXT,
                chat_title TEXT,
                sender_id TEXT,
                sender_name TEXT,
                text TEXT,
                timestamp TIMESTAMP,
                is_outgoing BOOLEAN,
                reply_to_msg_id INTEGER,
                topic_id INTEGER,
                media_type TEXT,
                account TEXT,
                PRIMARY KEY (id, chat_id, account)
            );
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tg_msg_chat ON telegram_messages(chat_id, account, timestamp);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tg_msg_text ON telegram_messages(text);")
        conn.commit()

    # Automatically purge messages older than retention window on startup
    try:
        cleanup_old_messages()
    except Exception as e:
        logger.debug("Initial cleanup warning: %s", e)


# Initialize schema immediately on import
try:
    init_db()
except Exception as e:
    logger.warning("Could not initialize telegram SQLite message store: %s", e)


def store_message(
    msg_id: int,
    chat_id: str,
    sender_id: Optional[str],
    sender_name: Optional[str],
    text: str,
    timestamp: Optional[datetime],
    is_outgoing: bool,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    media_type: Optional[str] = None,
    chat_title: Optional[str] = None,
    chat_username: Optional[str] = None,
    chat_type: Optional[str] = None,
    account: str = "default",
):
    """Inserts or updates a single message in SQLite and updates the chat metadata (including username and user ID)."""
    if not msg_id or not chat_id:
        return
    iso_time = timestamp.isoformat() if timestamp else datetime.now(timezone.utc).isoformat()
    clean_username = str(chat_username).lstrip("@").strip() if chat_username else None
    
    # Explicitly annotate photo/media attachment if text is empty
    stored_text = text or ""
    if not stored_text and media_type:
        stored_text = f"[{media_type or 'Photo'} attachment on Telegram server - msg_id={msg_id}]"
    elif media_type and not stored_text.lower().startswith("[photo"):
        stored_text = f"[{media_type or 'Photo'} attachment on Telegram server - msg_id={msg_id}] {stored_text}"

    try:
        with _get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO telegram_messages (
                    id, chat_id, chat_title, sender_id, sender_name, text,
                    timestamp, is_outgoing, reply_to_msg_id, topic_id, media_type, account
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    str(chat_id),
                    chat_title,
                    str(sender_id) if sender_id else None,
                    sender_name,
                    stored_text,
                    iso_time,
                    bool(is_outgoing),
                    reply_to_msg_id,
                    topic_id,
                    media_type,
                    str(account).lower(),
                ),
            )
            # Update last activity, username, and type in telegram_chats
            conn.execute(
                """
                INSERT INTO telegram_chats (chat_id, account, title, username, chat_type, last_message_time)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(chat_id, account) DO UPDATE SET
                    title = coalesce(excluded.title, telegram_chats.title),
                    username = coalesce(excluded.username, telegram_chats.username),
                    chat_type = coalesce(excluded.chat_type, telegram_chats.chat_type),
                    last_message_time = excluded.last_message_time
                """,
                (str(chat_id), str(account).lower(), chat_title, clean_username, chat_type, iso_time),
            )
            conn.commit()

        # Check if periodic retention purge is due (every 6 hours)
        maybe_run_periodic_cleanup()
    except Exception as e:
        logger.debug("Failed saving message %s into SQLite: %s", msg_id, e)


def get_local_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    account: str = "default",
) -> List[Dict[str, Any]]:
    """Retrieves cached message history from SQLite by User ID, Chat ID, or Username."""
    clean_account = str(account).lower()
    clean_chat = str(chat_id).strip()
    clean_username = clean_chat.lstrip("@").lower()
    try:
        with _get_connection() as conn:
            query = """
                SELECT id, chat_id, sender_id, sender_name, text, timestamp,
                       is_outgoing, reply_to_msg_id, topic_id, media_type
                FROM telegram_messages
                WHERE account = ?
                  AND (
                    chat_id = ?
                    OR chat_id IN (
                        SELECT chat_id FROM telegram_chats
                        WHERE LOWER(username) = ? OR LOWER(username) = ?
                    )
                  )
            """
            params = [clean_account, clean_chat, clean_username, f"@{clean_username}"]
            if offset_id > 0:
                query += " AND id < ?"
                params.append(offset_id)

            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()
            return [
                {
                    "id": r["id"],
                    "sender_id": r["sender_id"],
                    "sender_name": r["sender_name"],
                    "text": r["text"],
                    "date": r["timestamp"],
                    "is_reply": bool(r["reply_to_msg_id"]),
                    "reply_to_msg_id": r["reply_to_msg_id"],
                    "topic_id": r["topic_id"],
                    "media_type": r["media_type"],
                    "is_outgoing": bool(r["is_outgoing"]),
                    "source": "local_sqlite",
                }
                for r in rows
            ]
    except Exception as e:
        logger.debug("Error reading local SQLite history: %s", e)
        return []


def search_local_messages(
    query: str,
    chat_id: Optional[str] = None,
    limit: int = 20,
    account: str = "default",
) -> List[Dict[str, Any]]:
    """Performs instant keyword search on local SQLite messages matching text, sender username, or User ID."""
    clean_account = str(account).lower()
    clean_query = str(query).strip()
    try:
        with _get_connection() as conn:
            sql = """
                SELECT id, chat_id, chat_title, sender_id, sender_name, text, timestamp,
                       is_outgoing, media_type
                FROM telegram_messages
                WHERE account = ?
                  AND (text LIKE ? OR sender_name LIKE ? OR sender_id = ?)
            """
            params = [clean_account, f"%{clean_query}%", f"%{clean_query}%", clean_query]
            if chat_id:
                clean_chat = str(chat_id).strip()
                clean_u = clean_chat.lstrip("@").lower()
                sql += """ AND (
                    chat_id = ?
                    OR chat_id IN (SELECT chat_id FROM telegram_chats WHERE LOWER(username) = ?)
                )"""
                params.extend([clean_chat, clean_u])

            sql += " ORDER BY id DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "id": r["id"],
                    "chat_id": r["chat_id"],
                    "chat_title": r["chat_title"],
                    "sender_id": r["sender_id"],
                    "sender_name": r["sender_name"],
                    "text": r["text"],
                    "date": r["timestamp"],
                    "is_outgoing": bool(r["is_outgoing"]),
                    "media_type": r["media_type"],
                    "source": "local_sqlite",
                }
                for r in rows
            ]
    except Exception as e:
        logger.debug("Error searching local SQLite messages: %s", e)
        return []


def attach_realtime_listener(client: TelegramClient, account: str = "default"):
    """
    Attaches a 24/7 real-time NewMessage listener to the Telegram client.
    Automatically captures and saves ALL incoming and outgoing messages into SQLite.
    """
    client_id = f"{id(client)}_{account}"
    if client_id in _ATTACHED_CLIENTS:
        return
    _ATTACHED_CLIENTS.add(client_id)

    account_key = str(account).lower()

    @client.on(events.NewMessage)
    async def _on_new_message(event: events.NewMessage.Event):
        try:
            msg = event.message
            chat_id = str(event.chat_id)
            sender_id = str(msg.sender_id) if msg.sender_id else None

            # Safely get sender title/name
            try:
                if msg.out:
                    sender_name = "Me"
                else:
                    sender = await event.get_sender()
                    sender_name = (
                        getattr(sender, "username", None)
                        or getattr(sender, "first_name", None)
                        or getattr(sender, "title", None)
                        or "Unknown"
                    )
            except Exception:
                sender_name = "Me" if msg.out else "Unknown"

            # Safely get chat title and username
            chat_username = None
            chat_type = None
            try:
                chat = await event.get_chat()
                chat_title = (
                    getattr(chat, "title", None)
                    or getattr(chat, "first_name", None)
                    or getattr(chat, "username", chat_id)
                )
                chat_username = getattr(chat, "username", None)
                chat_type = "user" if getattr(event, "is_private", False) else ("channel" if getattr(event, "is_channel", False) else "group")
            except Exception:
                chat_title = str(chat_id)

            media_type = type(msg.media).__name__ if msg.media else None
            reply_to_msg_id = msg.reply_to.reply_to_msg_id if msg.reply_to else None

            topic_id = None
            if hasattr(msg, "reply_to") and msg.reply_to and getattr(msg.reply_to, "forum_topic", False):
                topic_id = msg.reply_to.reply_to_msg_id

            store_message(
                msg_id=msg.id,
                chat_id=chat_id,
                sender_id=sender_id,
                sender_name=sender_name,
                text=msg.text or "",
                timestamp=msg.date,
                is_outgoing=bool(msg.out),
                reply_to_msg_id=reply_to_msg_id,
                topic_id=topic_id,
                media_type=media_type,
                chat_title=chat_title,
                chat_username=chat_username,
                chat_type=chat_type,
                account=account_key,
            )
            logger.info("💾 Auto-saved Telegram message %d from chat %s (%s) into SQLite", msg.id, chat_title, "outgoing" if msg.out else "incoming")
        except Exception as e:
            logger.debug("Error in auto-save listener: %s", e)

    logger.info("Registered 24/7 real-time SQLite message auto-save listener for Telegram account '%s'", account)
