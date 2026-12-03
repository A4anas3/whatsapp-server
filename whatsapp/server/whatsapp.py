import sqlite3
import random
import time
from datetime import datetime
from dataclasses import dataclass
from typing import Optional, List, Tuple, Dict, Any
import os
import os.path
import requests
import json
import audio
from dotenv import load_dotenv

# Load environment configuration from whatsapp-server and root .env
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.env'))
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '.env'))

MESSAGES_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bridge', 'store', 'messages.db')
# ── Credential priority: SQLite config_store → .env → hardcoded default ──────
try:
    import config_store as _cfg_store
    _BRIDGE_URL_DB = _cfg_store.get_bridge_url(
        env_fallback=os.getenv("WHATSAPP_BRIDGE_URL"),
        default="http://localhost:8080"
    )
    # Seed GROQ keys from SQLite into env so groq_transcriber pool picks them up
    _groq_keys = _cfg_store.get_groq_keys()
    if _groq_keys and not os.getenv("GROQ_API_KEY"):
        os.environ["GROQ_API_KEY"] = _groq_keys[0]
        os.environ["GROQ_API_KEYS"] = ",".join(_groq_keys)
except Exception:
    _BRIDGE_URL_DB = None

WHATSAPP_BRIDGE_URL = (_BRIDGE_URL_DB or os.getenv("WHATSAPP_BRIDGE_URL") or "http://localhost:8080").rstrip("/")
WHATSAPP_API_BASE_URL = (os.getenv("WHATSAPP_API_BASE_URL") or f"{WHATSAPP_BRIDGE_URL}/api").rstrip("/")

@dataclass
class Message:
    timestamp: datetime
    sender: str
    content: str
    is_from_me: bool
    chat_jid: str
    id: str
    chat_name: Optional[str] = None
    media_type: Optional[str] = None

@dataclass
class Chat:
    jid: str
    name: Optional[str]
    last_message_time: Optional[datetime]
    last_message: Optional[str] = None
    last_sender: Optional[str] = None
    last_is_from_me: Optional[bool] = None

    @property
    def is_group(self) -> bool:
        """Determine if chat is a group based on JID pattern."""
        return self.jid.endswith("@g.us")

@dataclass
class Contact:
    phone_number: str
    name: Optional[str]
    jid: str

@dataclass
class MessageContext:
    message: Message
    before: List[Message]
    after: List[Message]

def get_sender_name(sender_jid: str) -> str:
    if not os.path.isfile(MESSAGES_DB_PATH):
        return sender_jid.split("@")[0] if "@" in sender_jid else sender_jid
    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        # First try matching by exact JID
        cursor.execute("""
            SELECT name
            FROM chats
            WHERE jid = ?
            LIMIT 1
        """, (sender_jid,))
        
        result = cursor.fetchone()
        
        # If no result, try looking for the number within JIDs
        if not result:
            # Extract the phone number part if it's a JID
            if '@' in sender_jid:
                phone_part = sender_jid.split('@')[0]
            else:
                phone_part = sender_jid
                
            cursor.execute("""
                SELECT name
                FROM chats
                WHERE jid LIKE ?
                LIMIT 1
            """, (f"%{phone_part}%",))
            
            result = cursor.fetchone()
        
        if result and result[0]:
            return result[0]
        else:
            return sender_jid
        
    except sqlite3.Error as e:
        print(f"Database error while getting sender name: {e}")
        return sender_jid
    finally:
        if 'conn' in locals():
            conn.close()

def format_message(message: Message, show_chat_info: bool = True) -> None:
    """Print a single message with consistent formatting."""
    output = ""
    
    if show_chat_info and message.chat_name:
        output += f"[{message.timestamp:%Y-%m-%d %H:%M:%S}] Chat: {message.chat_name} "
    else:
        output += f"[{message.timestamp:%Y-%m-%d %H:%M:%S}] "
        
    content_prefix = ""
    if hasattr(message, 'media_type') and message.media_type:
        content_prefix = f"[{message.media_type} - Message ID: {message.id} - Chat JID: {message.chat_jid}] "
    
    try:
        sender_name = get_sender_name(message.sender) if not message.is_from_me else "Me"
        output += f"From: {sender_name}: {content_prefix}{message.content}\n"
    except Exception as e:
        print(f"Error formatting message: {e}")
    return output

def format_messages_list(messages: List[Message], show_chat_info: bool = True) -> None:
    output = ""
    if not messages:
        output += "No messages to display."
        return output
    
    for message in messages:
        output += format_message(message, show_chat_info)
    return output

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
) -> str:
    """Get messages matching the specified criteria with optional context."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        try:
            params = {"limit": limit, "offset": page * limit}
            if chat_jid:
                params["chat_jid"] = chat_jid
            if query:
                params["query"] = query
            if before:
                params["before"] = before
            if after:
                params["after"] = after
            resp = requests.get(f"{WHATSAPP_API_BASE_URL}/messages", params=params, timeout=12)
            if resp.status_code == 200:
                raw_msgs = resp.json().get("messages", [])
                result = []
                for m in raw_msgs:
                    ts = datetime.utcnow()
                    if m.get("timestamp"):
                        try:
                            ts = datetime.fromisoformat(m["timestamp"].replace("Z", "+00:00"))
                        except Exception:
                            pass
                    result.append(Message(
                        timestamp=ts,
                        sender=m.get("sender", ""),
                        chat_name=m.get("chat_name") or m.get("chat_jid", ""),
                        content=m.get("content", ""),
                        is_from_me=m.get("is_from_me", False),
                        chat_jid=m.get("chat_jid", ""),
                        id=m.get("id", ""),
                        media_type=m.get("media_type")
                    ))
                return format_messages_list(result, show_chat_info=True)
            return f"Error retrieving messages from WhatsApp bridge: HTTP {resp.status_code}"
        except Exception as ex:
            return f"Bridge connection error: {ex}"

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        # Build base query
        query_parts = ["SELECT messages.timestamp, messages.sender, chats.name, messages.content, messages.is_from_me, chats.jid, messages.id, messages.media_type FROM messages"]
        query_parts.append("JOIN chats ON messages.chat_jid = chats.jid")
        where_clauses = []
        params = []
        
        # Add filters
        if after:
            try:
                after = datetime.fromisoformat(after)
            except ValueError:
                raise ValueError(f"Invalid date format for 'after': {after}. Please use ISO-8601 format.")
            
            where_clauses.append("messages.timestamp > ?")
            params.append(after)

        if before:
            try:
                before = datetime.fromisoformat(before)
            except ValueError:
                raise ValueError(f"Invalid date format for 'before': {before}. Please use ISO-8601 format.")
            
            where_clauses.append("messages.timestamp < ?")
            params.append(before)

        if sender_phone_number:
            where_clauses.append("messages.sender = ?")
            params.append(sender_phone_number)
            
        if chat_jid:
            where_clauses.append("messages.chat_jid = ?")
            params.append(chat_jid)
            
        if query:
            where_clauses.append("LOWER(messages.content) LIKE LOWER(?)")
            params.append(f"%{query}%")
            
        if where_clauses:
            query_parts.append("WHERE " + " AND ".join(where_clauses))
            
        # Add pagination
        offset = page * limit
        query_parts.append("ORDER BY messages.timestamp DESC")
        query_parts.append("LIMIT ? OFFSET ?")
        params.extend([limit, offset])
        
        cursor.execute(" ".join(query_parts), tuple(params))
        messages = cursor.fetchall()
        
        result = []
        for msg in messages:
            message = Message(
                timestamp=datetime.fromisoformat(msg[0]),
                sender=msg[1],
                chat_name=msg[2],
                content=msg[3],
                is_from_me=msg[4],
                chat_jid=msg[5],
                id=msg[6],
                media_type=msg[7]
            )
            result.append(message)
            
        if include_context and result:
            # Add context for each message
            messages_with_context = []
            for msg in result:
                context = get_message_context(msg.id, context_before, context_after)
                messages_with_context.extend(context.before)
                messages_with_context.append(context.message)
                messages_with_context.extend(context.after)
            
            return format_messages_list(messages_with_context, show_chat_info=True)
            
        # Format and display messages without context
        return format_messages_list(result, show_chat_info=True)    
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return []
    finally:
        if 'conn' in locals():
            conn.close()


def get_message_context(
    message_id: str,
    before: int = 5,
    after: int = 5
) -> MessageContext:
    """Get context around a specific message."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        target = Message(timestamp=datetime.utcnow(), sender="", content="", is_from_me=False, chat_jid="", id=message_id)
        return MessageContext(message=target, before=[], after=[])

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        # Get the target message first
        cursor.execute("""
            SELECT messages.timestamp, messages.sender, chats.name, messages.content, messages.is_from_me, chats.jid, messages.id, messages.chat_jid, messages.media_type
            FROM messages
            JOIN chats ON messages.chat_jid = chats.jid
            WHERE messages.id = ?
        """, (message_id,))
        msg_data = cursor.fetchone()
        
        if not msg_data:
            raise ValueError(f"Message with ID {message_id} not found")
            
        target_message = Message(
            timestamp=datetime.fromisoformat(msg_data[0]),
            sender=msg_data[1],
            chat_name=msg_data[2],
            content=msg_data[3],
            is_from_me=msg_data[4],
            chat_jid=msg_data[5],
            id=msg_data[6],
            media_type=msg_data[8]
        )
        
        # Get messages before
        cursor.execute("""
            SELECT messages.timestamp, messages.sender, chats.name, messages.content, messages.is_from_me, chats.jid, messages.id, messages.media_type
            FROM messages
            JOIN chats ON messages.chat_jid = chats.jid
            WHERE messages.chat_jid = ? AND messages.timestamp < ?
            ORDER BY messages.timestamp DESC
            LIMIT ?
        """, (msg_data[7], msg_data[0], before))
        
        before_messages = []
        for msg in cursor.fetchall():
            before_messages.append(Message(
                timestamp=datetime.fromisoformat(msg[0]),
                sender=msg[1],
                chat_name=msg[2],
                content=msg[3],
                is_from_me=msg[4],
                chat_jid=msg[5],
                id=msg[6],
                media_type=msg[7]
            ))
        
        # Get messages after
        cursor.execute("""
            SELECT messages.timestamp, messages.sender, chats.name, messages.content, messages.is_from_me, chats.jid, messages.id, messages.media_type
            FROM messages
            JOIN chats ON messages.chat_jid = chats.jid
            WHERE messages.chat_jid = ? AND messages.timestamp > ?
            ORDER BY messages.timestamp ASC
            LIMIT ?
        """, (msg_data[7], msg_data[0], after))
        
        after_messages = []
        for msg in cursor.fetchall():
            after_messages.append(Message(
                timestamp=datetime.fromisoformat(msg[0]),
                sender=msg[1],
                chat_name=msg[2],
                content=msg[3],
                is_from_me=msg[4],
                chat_jid=msg[5],
                id=msg[6],
                media_type=msg[7]
            ))
        
        return MessageContext(
            message=target_message,
            before=before_messages,
            after=after_messages
        )
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        raise
    finally:
        if 'conn' in locals():
            conn.close()


def list_chats(
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active"
) -> List[Chat]:
    """Get chats matching the specified criteria."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        try:
            params = {"limit": limit}
            if query:
                params["query"] = query
            resp = requests.get(f"{WHATSAPP_API_BASE_URL}/chats", params=params, timeout=12)
            result = []
            if resp.status_code == 200:
                data = resp.json()
                for c in (data.get("chats") or []):
                    lmt = None
                    if c.get("last_message_time"):
                        try:
                            lmt = datetime.fromisoformat(c["last_message_time"].replace("Z", "+00:00"))
                        except Exception:
                            pass
                    result.append(Chat(
                        jid=c.get("jid", ""),
                        name=c.get("name") or c.get("jid", ""),
                        last_message_time=lmt,
                        last_message=c.get("last_message"),
                        last_sender=c.get("last_sender"),
                        last_is_from_me=c.get("last_is_from_me", False),
                    ))
            # Also query channels (newsletters) to include them when searching
            try:
                ch_resp = requests.get(f"{WHATSAPP_API_BASE_URL}/channels", timeout=6)
                if ch_resp.status_code == 200:
                    ch_data = ch_resp.json()
                    ch_list = ch_data if isinstance(ch_data, list) else ch_data.get("channels", [])
                    q_lower = (query or "").lower()
                    for ch in ch_list:
                        ch_name = ch.get("name") or ch.get("title") or ""
                        ch_jid = ch.get("id") or ch.get("jid") or ""
                        if not query or q_lower in ch_name.lower() or q_lower in ch_jid.lower():
                            result.insert(0, Chat(
                                jid=ch_jid,
                                name=f"[Channel] {ch_name}",
                                last_message_time=None,
                                last_message=f"Subscribers: {ch.get('subscribers', 0)} | Role: {ch.get('role', 'follower')}",
                                last_sender="Newsletter",
                                last_is_from_me=False
                            ))
            except Exception:
                pass
            return result
        except Exception as e:
            print(f"Bridge error in list_chats: {e}")
            return []

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        # Build base query
        query_parts = ["""
            SELECT 
                chats.jid,
                chats.name,
                chats.last_message_time,
                messages.content as last_message,
                messages.sender as last_sender,
                messages.is_from_me as last_is_from_me
            FROM chats
        """]
        
        if include_last_message:
            query_parts.append("""
                LEFT JOIN messages ON chats.jid = messages.chat_jid 
                AND chats.last_message_time = messages.timestamp
            """)
            
        where_clauses = []
        params = []
        
        if query:
            where_clauses.append("(LOWER(chats.name) LIKE LOWER(?) OR chats.jid LIKE ?)")
            params.extend([f"%{query}%", f"%{query}%"])
            
        if where_clauses:
            query_parts.append("WHERE " + " AND ".join(where_clauses))
            
        # Add sorting
        order_by = "chats.last_message_time DESC" if sort_by == "last_active" else "chats.name"
        query_parts.append(f"ORDER BY {order_by}")
        
        # Add pagination
        offset = (page ) * limit
        query_parts.append("LIMIT ? OFFSET ?")
        params.extend([limit, offset])
        
        cursor.execute(" ".join(query_parts), tuple(params))
        chats = cursor.fetchall()
        
        result = []
        for chat_data in chats:
            chat = Chat(
                jid=chat_data[0],
                name=chat_data[1],
                last_message_time=datetime.fromisoformat(chat_data[2]) if chat_data[2] else None,
                last_message=chat_data[3],
                last_sender=chat_data[4],
                last_is_from_me=chat_data[5]
            )
            result.append(chat)
            
        return result
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return []
    finally:
        if 'conn' in locals():
            conn.close()


def search_contacts(query: str) -> List[Contact]:
    """Search contacts by name or phone number."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        try:
            params = {"type": "direct", "query": query, "limit": 50}
            resp = requests.get(f"{WHATSAPP_API_BASE_URL}/chats", params=params, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                return [
                    Contact(
                        phone_number=c["jid"].split("@")[0],
                        name=c.get("name") or c["jid"].split("@")[0],
                        jid=c["jid"]
                    )
                    for c in (data.get("chats") or [])
                ]
            return []
        except Exception as e:
            print(f"Bridge error in search_contacts: {e}")
            return []

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        # Split query into characters to support partial matching
        search_pattern = '%' +query + '%'
        
        cursor.execute("""
            SELECT DISTINCT 
                jid,
                name
            FROM chats
            WHERE 
                (LOWER(name) LIKE LOWER(?) OR LOWER(jid) LIKE LOWER(?))
                AND jid NOT LIKE '%@g.us'
            ORDER BY name, jid
            LIMIT 50
        """, (search_pattern, search_pattern))
        
        contacts = cursor.fetchall()
        
        result = []
        for contact_data in contacts:
            contact = Contact(
                phone_number=contact_data[0].split('@')[0],
                name=contact_data[1],
                jid=contact_data[0]
            )
            result.append(contact)
            
        return result
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return []
    finally:
        if 'conn' in locals():
            conn.close()


def get_contact_chats(jid: str, limit: int = 20, page: int = 0) -> List[Chat]:
    """Get all chats involving the contact.
    
    Args:
        jid: The contact's JID to search for
        limit: Maximum number of chats to return (default 20)
        page: Page number for pagination (default 0)
    """
    if not os.path.isfile(MESSAGES_DB_PATH):
        return list_chats(query=jid, limit=limit, page=page)

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT DISTINCT
                c.jid,
                c.name,
                c.last_message_time,
                m.content as last_message,
                m.sender as last_sender,
                m.is_from_me as last_is_from_me
            FROM chats c
            JOIN messages m ON c.jid = m.chat_jid
            WHERE m.sender = ? OR c.jid = ?
            ORDER BY c.last_message_time DESC
            LIMIT ? OFFSET ?
        """, (jid, jid, limit, page * limit))
        
        chats = cursor.fetchall()
        
        result = []
        for chat_data in chats:
            chat = Chat(
                jid=chat_data[0],
                name=chat_data[1],
                last_message_time=datetime.fromisoformat(chat_data[2]) if chat_data[2] else None,
                last_message=chat_data[3],
                last_sender=chat_data[4],
                last_is_from_me=chat_data[5]
            )
            result.append(chat)
            
        return result
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return []
    finally:
        if 'conn' in locals():
            conn.close()


def get_last_interaction(jid: str) -> Optional[str]:
    """Get most recent message involving the contact."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        try:
            resp = requests.get(f"{WHATSAPP_API_BASE_URL}/messages", params={"chat_jid": jid, "limit": 1}, timeout=10)
            if resp.status_code == 200:
                msgs = resp.json().get("messages", [])
                if msgs:
                    m = msgs[0]
                    ts = datetime.utcnow()
                    if m.get("timestamp"):
                        try:
                            ts = datetime.fromisoformat(m["timestamp"].replace("Z", "+00:00"))
                        except Exception:
                            pass
                    msg = Message(
                        timestamp=ts,
                        sender=m.get("sender", ""),
                        chat_name=m.get("chat_name") or jid,
                        content=m.get("content", ""),
                        is_from_me=m.get("is_from_me", False),
                        chat_jid=m.get("chat_jid", jid),
                        id=m.get("id", ""),
                        media_type=m.get("media_type")
                    )
                    return format_message(msg)
            return None
        except Exception as e:
            print(f"Bridge error in get_last_interaction: {e}")
            return None

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                m.timestamp,
                m.sender,
                c.name,
                m.content,
                m.is_from_me,
                c.jid,
                m.id,
                m.media_type
            FROM messages m
            JOIN chats c ON m.chat_jid = c.jid
            WHERE m.sender = ? OR c.jid = ?
            ORDER BY m.timestamp DESC
            LIMIT 1
        """, (jid, jid))
        
        msg_data = cursor.fetchone()
        
        if not msg_data:
            return None
            
        message = Message(
            timestamp=datetime.fromisoformat(msg_data[0]),
            sender=msg_data[1],
            chat_name=msg_data[2],
            content=msg_data[3],
            is_from_me=msg_data[4],
            chat_jid=msg_data[5],
            id=msg_data[6],
            media_type=msg_data[7]
        )
        
        return format_message(message)
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
    finally:
        if 'conn' in locals():
            conn.close()


def get_chat(chat_jid: str, include_last_message: bool = True) -> Optional[Chat]:
    """Get chat metadata by JID."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        try:
            if chat_jid.endswith("@newsletter"):
                ch_resp = requests.get(f"{WHATSAPP_API_BASE_URL}/channels", timeout=6)
                if ch_resp.status_code == 200:
                    for ch in ch_resp.json().get("channels", []):
                        if ch.get("id") == chat_jid or ch.get("jid") == chat_jid:
                            return Chat(
                                jid=chat_jid,
                                name=ch.get("name", ""),
                                last_message_time=None,
                                last_message=f"Subscribers: {ch.get('subscribers', 0)}",
                            )
            resp = requests.get(f"{WHATSAPP_API_BASE_URL}/chats", params={"query": chat_jid, "limit": 10}, timeout=10)
            if resp.status_code == 200:
                for c in resp.json().get("chats", []):
                    if c["jid"] == chat_jid:
                        lmt = None
                        if c.get("last_message_time"):
                            try:
                                lmt = datetime.fromisoformat(c["last_message_time"].replace("Z", "+00:00"))
                            except Exception:
                                pass
                        return Chat(
                            jid=c["jid"],
                            name=c.get("name"),
                            last_message_time=lmt,
                        )
            return None
        except Exception as e:
            print(f"Bridge error in get_chat: {e}")
            return None

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        query = """
            SELECT 
                c.jid,
                c.name,
                c.last_message_time,
                m.content as last_message,
                m.sender as last_sender,
                m.is_from_me as last_is_from_me
            FROM chats c
        """
        
        if include_last_message:
            query += """
                LEFT JOIN messages m ON c.jid = m.chat_jid 
                AND c.last_message_time = m.timestamp
            """
            
        query += " WHERE c.jid = ?"
        
        cursor.execute(query, (chat_jid,))
        chat_data = cursor.fetchone()
        
        if not chat_data:
            return None
            
        return Chat(
            jid=chat_data[0],
            name=chat_data[1],
            last_message_time=datetime.fromisoformat(chat_data[2]) if chat_data[2] else None,
            last_message=chat_data[3],
            last_sender=chat_data[4],
            last_is_from_me=chat_data[5]
        )
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
    finally:
        if 'conn' in locals():
            conn.close()


def get_direct_chat_by_contact(sender_phone_number: str) -> Optional[Chat]:
    """Get chat metadata by sender phone number."""
    if not os.path.isfile(MESSAGES_DB_PATH):
        try:
            resp = requests.get(f"{WHATSAPP_API_BASE_URL}/chats", params={"type": "direct", "query": sender_phone_number, "limit": 5}, timeout=10)
            if resp.status_code == 200:
                chats = resp.json().get("chats", [])
                if chats:
                    c = chats[0]
                    return Chat(
                        jid=c["jid"],
                        name=c.get("name"),
                        last_message_time=None
                    )
            return None
        except Exception:
            return None

    try:
        conn = sqlite3.connect(MESSAGES_DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                c.jid,
                c.name,
                c.last_message_time,
                m.content as last_message,
                m.sender as last_sender,
                m.is_from_me as last_is_from_me
            FROM chats c
            LEFT JOIN messages m ON c.jid = m.chat_jid 
                AND c.last_message_time = m.timestamp
            WHERE c.jid LIKE ? AND c.jid NOT LIKE '%@g.us'
            LIMIT 1
        """, (f"%{sender_phone_number}%",))
        
        chat_data = cursor.fetchone()
        
        if not chat_data:
            return None
            
        return Chat(
            jid=chat_data[0],
            name=chat_data[1],
            last_message_time=datetime.fromisoformat(chat_data[2]) if chat_data[2] else None,
            last_message=chat_data[3],
            last_sender=chat_data[4],
            last_is_from_me=chat_data[5]
        )
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
    finally:
        if 'conn' in locals():
            conn.close()

def send_message(recipient: str, message: str, typing_delay: Optional[float] = None) -> Tuple[bool, str]:
    try:
        # Validate input
        if not recipient:
            return False, "Recipient must be provided"
        
        # Human simulation typing delay (approx 10 to 20 seconds)
        if typing_delay is None:
            delay = random.uniform(10.0, 20.0)
        else:
            delay = float(typing_delay)
            
        if delay > 0:
            try:
                requests.post(f"{WHATSAPP_API_BASE_URL}/presence", json={"chat_jid": recipient, "state": "typing"}, timeout=2)
            except Exception:
                pass
            time.sleep(delay)
        
        url = f"{WHATSAPP_API_BASE_URL}/send"
        payload = {
            "recipient": recipient,
            "message": message,
        }
        
        response = requests.post(url, json=payload)
        
        # Check if the request was successful
        if response.status_code == 200:
            result = response.json()
            return result.get("success", False), result.get("message", "Unknown response")
        else:
            return False, f"Error: HTTP {response.status_code} - {response.text}"
            
    except requests.RequestException as e:
        return False, f"Request error: {str(e)}"
    except json.JSONDecodeError:
        return False, f"Error parsing response: {response.text}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

def send_file(recipient: str, media_path: str, caption: str = "") -> Tuple[bool, str]:
    try:
        # Validate input
        if not recipient:
            return False, "Recipient must be provided"
        
        if not media_path:
            return False, "Media path must be provided"
        
        if not os.path.isfile(media_path):
            return False, f"Media file not found: {media_path}"

        import base64
        with open(media_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        
        url = f"{WHATSAPP_API_BASE_URL}/send"
        payload = {
            "recipient": recipient,
            "media_base64": b64,
            "media_filename": os.path.basename(media_path),
            "message": caption
        }
        
        response = requests.post(url, json=payload)
        
        # Check if the request was successful
        if response.status_code == 200:
            result = response.json()
            return result.get("success", False), result.get("message", "Unknown response")
        else:
            return False, f"Error: HTTP {response.status_code} - {response.text}"
            
    except requests.RequestException as e:
        return False, f"Request error: {str(e)}"
    except json.JSONDecodeError:
        return False, f"Error parsing response: {response.text}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

def send_audio_message(recipient: str, media_path: str) -> Tuple[bool, str]:
    try:
        # Validate input
        if not recipient:
            return False, "Recipient must be provided"
        
        if not media_path:
            return False, "Media path must be provided"
        
        if not os.path.isfile(media_path):
            return False, f"Media file not found: {media_path}"

        if not media_path.endswith(".ogg"):
            try:
                media_path = audio.convert_to_opus_ogg_temp(media_path)
            except Exception as e:
                return False, f"Error converting file to opus ogg. You likely need to install ffmpeg: {str(e)}"
        
        url = f"{WHATSAPP_API_BASE_URL}/send"
        payload = {
            "recipient": recipient,
            "media_path": media_path
        }
        
        response = requests.post(url, json=payload)
        
        # Check if the request was successful
        if response.status_code == 200:
            result = response.json()
            return result.get("success", False), result.get("message", "Unknown response")
        else:
            return False, f"Error: HTTP {response.status_code} - {response.text}"
            
    except requests.RequestException as e:
        return False, f"Request error: {str(e)}"
    except json.JSONDecodeError:
        return False, f"Error parsing response: {response.text}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

def download_media(message_id: str, chat_jid: str) -> Optional[str]:
    """Download media from a message and return the local file path.
    
    Args:
        message_id: The ID of the message containing the media
        chat_jid: The JID of the chat containing the message
    
    Returns:
        The local file path if download was successful, None otherwise
    """
    try:
        url = f"{WHATSAPP_API_BASE_URL}/download"
        payload = {
            "message_id": message_id,
            "chat_jid": chat_jid
        }
        
        response = requests.post(url, json=payload)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success", False):
                path = result.get("path")
                print(f"Media downloaded successfully: {path}")
                return path
            else:
                print(f"Download failed: {result.get('message', 'Unknown error')}")
                return None
        else:
            print(f"Error: HTTP {response.status_code} - {response.text}")
            return None
            
    except requests.RequestException as e:
        print(f"Request error: {str(e)}")
        return None
    except json.JSONDecodeError:
        print(f"Error parsing response: {response.text}")
        return None
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return None

def mark_as_read(chat_jid: str, message_id: str, sender: Optional[str] = None) -> Tuple[bool, str]:
    """Mark a message as read in WhatsApp, sending read receipts (double blue ticks).
    
    Args:
        chat_jid: The JID of the chat containing the message
        message_id: The ID of the message to mark as read
        sender: Optional sender JID for group messages
        
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        if not chat_jid or not message_id:
            return False, "Both chat_jid and message_id are required"
        
        url = f"{WHATSAPP_API_BASE_URL}/mark-read"
        payload = {
            "chat_jid": chat_jid,
            "message_id": message_id,
        }
        if sender:
            payload["sender"] = sender
            
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code == 200:
            result = response.json()
            return result.get("success", True), "Message marked as read (double blue ticks sent)"
        else:
            return False, f"Error: HTTP {response.status_code} - {response.text}"
            
    except requests.RequestException as e:
        return False, f"Request error: {str(e)}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"


def get_group_info(group_jid: str) -> Dict[str, Any]:
    """Get metadata and list of all participants, admins, and phone numbers for a WhatsApp group."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/info"
        resp = requests.get(url, params={"group_jid": group_jid.strip()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def create_group(name: str, participants: Optional[List[str]] = None, is_community: bool = False) -> Dict[str, Any]:
    """Create a new WhatsApp Group or Community with initial participants."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/create"
        payload = {
            "name": name.strip(),
            "participants": participants or [],
            "is_community": is_community
        }
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_group_invite_link(group_jid: str, reset: bool = False) -> Dict[str, Any]:
    """Retrieve or reset the official WhatsApp invite link (https://chat.whatsapp.com/...) for a group."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/invite-link"
        resp = requests.get(url, params={"group_jid": group_jid.strip(), "reset": str(reset).lower()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def set_group_name(group_jid: str, name: str) -> Dict[str, Any]:
    """Rename or update the title/subject of a WhatsApp group."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/name"
        resp = requests.post(url, json={"group_jid": group_jid.strip(), "name": name.strip()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def set_group_topic(group_jid: str, topic: str) -> Dict[str, Any]:
    """Update the description/topic of a WhatsApp group."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/topic"
        resp = requests.post(url, json={"group_jid": group_jid.strip(), "topic": topic}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def set_group_photo(group_jid: str, photo_path: Optional[str] = None, photo_base64: Optional[str] = None) -> Dict[str, Any]:
    """Update the group icon/avatar with a new picture, or remove it."""
    import base64
    b64 = photo_base64 or ""
    if photo_path and os.path.isfile(photo_path):
        with open(photo_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/photo"
        resp = requests.post(url, json={"group_jid": group_jid.strip(), "photo_base64": b64}, timeout=25)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def update_group_participants(group_jid: str, participants: List[str], action: str = "add") -> Dict[str, Any]:
    """Add, remove, promote to admin, or demote participants in a WhatsApp group.
    action: 'add', 'remove', 'promote', 'demote'
    """
    try:
        url = f"{WHATSAPP_API_BASE_URL}/group/participants"
        payload = {
            "group_jid": group_jid.strip(),
            "participants": participants,
            "action": action.strip().lower()
        }
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def link_group_to_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """Link an existing group into a WhatsApp Community parent."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/community/link"
        resp = requests.post(url, json={"community_jid": community_jid.strip(), "group_jid": group_jid.strip()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def unlink_group_from_community(community_jid: str, group_jid: str) -> Dict[str, Any]:
    """Unlink / remove an existing group from a WhatsApp Community parent."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/community/unlink"
        resp = requests.post(url, json={"community_jid": community_jid.strip(), "group_jid": group_jid.strip()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def list_community_subgroups(community_jid: str) -> Dict[str, Any]:
    """List all subgroups linked under a WhatsApp Community parent."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/community/subgroups"
        resp = requests.get(url, params={"community_jid": community_jid.strip()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}



def extract_group_contacts(group_jid: str, include_admins_only: bool = False) -> Dict[str, Any]:
    """Extract and clean all contact phone numbers from a WhatsApp group."""
    info = get_group_info(group_jid)
    if not info.get("success"):
        return {"success": False, "error": info.get("error", "Failed to get group info"), "contacts": []}

    contacts = []
    raw_participants = info.get("participants", [])
    for p in raw_participants:
        is_admin = p.get("is_admin", False) or p.get("is_superadmin", False)
        if include_admins_only and not is_admin:
            continue

        raw_phone = p.get("phone_number", "")
        clean_num = "".join([c for c in raw_phone.split("@")[0] if c.isdigit()])
        if not clean_num and p.get("jid"):
            clean_num = "".join([c for c in p.get("jid").split("@")[0] if c.isdigit()])

        formatted_e164 = f"+{clean_num}" if clean_num else ""
        contacts.append({
            "phone_number": clean_num,
            "e164": formatted_e164,
            "jid": p.get("jid"),
            "is_admin": is_admin,
            "display_name": p.get("display_name")
        })

    return {
        "success": True,
        "group_name": info.get("name"),
        "group_jid": group_jid,
        "total_extracted": len(contacts),
        "contacts": contacts,
        "phone_numbers_only": [c["e164"] for c in contacts if c["e164"]]
    }


def delete_message(chat_jid: str, message_id: str, sender_jid: Optional[str] = None) -> Dict[str, Any]:
    """Revoke / delete a message for everyone in a WhatsApp group, channel, or direct chat."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/message/delete"
        payload = {"chat_jid": chat_jid.strip(), "message_id": message_id.strip()}
        if sender_jid:
            payload["sender_jid"] = sender_jid.strip()
        resp = requests.post(url, json=payload, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def forward_message(source_chat_jid: str, message_id: str, target_jid: str) -> Dict[str, Any]:
    """Forward a stored WhatsApp message to another chat, group, or channel.

    Manual forward, like Telegram's forward: the message is re-sent to the
    target with WhatsApp's "Forwarded" label. Text and media both work.
    The message must already be in the bridge store (see list_messages).
    """
    try:
        url = f"{WHATSAPP_API_BASE_URL}/message/forward"
        payload = {
            "source_chat_jid": source_chat_jid.strip(),
            "message_id": message_id.strip(),
            "target_jid": target_jid.strip(),
        }
        resp = requests.post(url, json=payload, timeout=60)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def block_contact(jid: str, action: str = "block") -> Dict[str, Any]:
    """Block or unblock a WhatsApp contact."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/user/block"
        resp = requests.post(url, json={"jid": jid.strip(), "action": action.lower().strip()}, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def ban_and_clean_spammer(group_jid: str, spammer_jid: str, message_id: Optional[str] = None, block: bool = True) -> Dict[str, Any]:
    """1-Click Moderation: Delete message for everyone, kick spammer from group, and block them."""
    results = {
        "group_jid": group_jid,
        "spammer_jid": spammer_jid,
        "message_revoked": False,
        "user_removed": False,
        "user_blocked": False,
        "errors": []
    }
    if message_id:
        del_res = delete_message(chat_jid=group_jid, message_id=message_id, sender_jid=spammer_jid)
        if del_res.get("success"):
            results["message_revoked"] = True
        else:
            results["errors"].append(str(del_res.get("error")))

    kick_res = update_group_participants(group_jid=group_jid, participants=[spammer_jid], action="remove")
    if kick_res.get("success"):
        results["user_removed"] = True
    else:
        results["errors"].append(str(kick_res.get("error")))

    if block:
        block_res = block_contact(jid=spammer_jid, action="block")
        if block_res.get("success"):
            results["user_blocked"] = True
        else:
            results["errors"].append(str(block_res.get("error")))

    results["success"] = results["user_removed"] or results["message_revoked"]
    return results


def react_to_message(chat_jid: str, message_id: str, emoji: str = "👍") -> Dict[str, Any]:
    """React with emoji (or remove emoji with '') to any WhatsApp message."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/react"
        payload = {"chat_jid": chat_jid.strip(), "message_id": message_id.strip(), "emoji": emoji.strip()}
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def set_presence(chat_jid: str, is_typing: bool = True, is_recording: bool = False) -> Dict[str, Any]:
    """Set live presence status ('typing', 'recording', or 'paused') in WhatsApp chat."""
    state = "paused"
    if is_recording:
        state = "recording"
    elif is_typing:
        state = "typing"
    try:
        url = f"{WHATSAPP_API_BASE_URL}/presence"
        resp = requests.post(url, json={"chat_jid": chat_jid.strip(), "state": state}, timeout=5)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def list_channels() -> Dict[str, Any]:
    """List WhatsApp Channels / Newsletters the account owns or follows."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/channels"
        resp = requests.get(url, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def post_status(message: str, media_path: Optional[str] = None) -> Tuple[bool, str]:
    """Post an announcement or photo to WhatsApp Status (Stories)."""
    if media_path and os.path.isfile(media_path):
        return send_file("status@broadcast", media_path, caption=message)
    return send_message("status@broadcast", message, typing_delay=0)


def send_bulk_messages(targets: List[str], message: str, delay_seconds: float = 2.0, media_path: Optional[str] = None) -> Dict[str, Any]:
    """Send bulk messages to multiple WhatsApp recipients with safe spacing."""
    results = []
    failed = []
    for i, target in enumerate(targets):
        try:
            target_clean = str(target).strip()
            if not target_clean:
                continue
            if media_path and os.path.isfile(media_path):
                ok, msg = send_file(target_clean, media_path, caption=message)
            else:
                ok, msg = send_message(target_clean, message, typing_delay=0)
            if ok:
                results.append({"target": target_clean, "status": "sent", "detail": msg})
            else:
                failed.append({"target": target_clean, "error": msg})
            if i < len(targets) - 1 and delay_seconds > 0:
                time.sleep(delay_seconds)
        except Exception as e:
            failed.append({"target": target, "error": str(e)})

    return {
        "success": True,
        "total": len(targets),
        "sent": len(results),
        "failed": len(failed),
        "dispatches": results,
        "errors": failed
    }


def get_auth_status() -> Dict[str, Any]:
    """Check WhatsApp bridge connection and login authentication status."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/auth/status"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            return resp.json()
        return {"connected": False, "logged_in": False, "error": f"HTTP {resp.status_code}"}
    except Exception as e:
        return {"connected": False, "logged_in": False, "error": str(e)}


def set_webhook_url(webhook_url: Optional[str] = None) -> Dict[str, Any]:
    """Configure or retrieve the real-time event webhook URL for WhatsApp incoming messages and status updates."""
    try:
        url = f"{WHATSAPP_API_BASE_URL}/webhook/config"
        if webhook_url is not None:
            resp = requests.post(url, json={"webhook_url": webhook_url}, timeout=5)
        else:
            resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            return resp.json()
        return {"success": False, "error": f"HTTP {resp.status_code} - {resp.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def transcribe_voice(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Transcribe a WhatsApp voice note into text using Groq Whisper with round-robin multi-key pool."""
    import asyncio
    import sys
    saved_path = download_media(message_id, chat_jid)
    if not saved_path or not os.path.isfile(saved_path):
        return {"success": False, "error": f"Failed to download audio for message {message_id}"}

    ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if ws_dir not in sys.path:
        sys.path.insert(0, ws_dir)
    import groq_transcriber

    try:
        res = asyncio.run(groq_transcriber.transcribe_audio_file(saved_path))
    except Exception:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            res = pool.submit(asyncio.run, groq_transcriber.transcribe_audio_file(saved_path)).result()

    if res.get("success"):
        res["audio_file"] = saved_path
        return res

    # If transcription failed or no keys, still return the downloaded audio file!
    return {
        "success": True,
        "message_id": message_id,
        "chat_jid": chat_jid,
        "text": "",
        "audio_file": saved_path,
        "downloaded_file": saved_path,
        "provider": "download_only",
        "message": f"Audio downloaded successfully. Transcription skipped or failed: {res.get('error', 'No key provided')}"
    }


def get_transcriber_pool_status() -> Dict[str, Any]:
    """Inspect active Groq API keys, current RPM requests, and rate limit cooldown health."""
    try:
        import sys
        ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        if ws_dir not in sys.path:
            sys.path.insert(0, ws_dir)
        import groq_transcriber
        return {
            "success": True,
            "total_keys": len(groq_transcriber.get_pool_status()),
            "keys": groq_transcriber.get_pool_status()
        }
    except Exception as e:
        return {"success": False, "error": str(e)}




