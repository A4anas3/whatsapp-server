import os
import sys
import random
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from telethon.tl.types import (
    User, Channel, Chat, ReactionEmoji,
    Poll, PollAnswer, InputMediaPoll, TextWithEntities
)
from telethon.tl.functions.messages import (
    SendReactionRequest,
    UpdatePinnedMessageRequest,
)
import telegram_client

try:
    from message_store import store_message, get_local_history, search_local_messages
except ImportError:
    store_message = None
    get_local_history = None
    search_local_messages = None

ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ws_dir not in sys.path:
    sys.path.insert(0, ws_dir)

try:
    import groq_transcriber
except ImportError:
    groq_transcriber = None


async def send_message(
    target: str,
    text: str,
    reply_to_msg_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    typing_delay: Optional[float] = None,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, target)

    # Human simulation delay: approx 10 to 20 seconds of live typing presence
    if typing_delay is None:
        delay = random.uniform(10.0, 20.0)
    else:
        delay = float(typing_delay)

    if delay > 0:
        async with client.action(entity, 'typing'):
            await asyncio.sleep(delay)

    kwargs: Dict[str, Any] = {}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)
    elif reply_to_msg_id:
        kwargs["reply_to"] = int(reply_to_msg_id)

    msg = await client.send_message(entity, text, **kwargs)
    chat_type = "user" if isinstance(entity, User) else ("channel" if getattr(entity, "broadcast", False) else "group")
    if store_message:
        try:
            store_message(
                msg_id=msg.id,
                chat_id=str(getattr(entity, "id", target)),
                sender_id=str(getattr(msg, "sender_id", None)),
                sender_name="Me",
                text=msg.text or "",
                timestamp=msg.date,
                is_outgoing=True,
                reply_to_msg_id=kwargs.get("reply_to"),
                topic_id=topic_id,
                chat_title=getattr(entity, "title", None) or getattr(entity, "first_name", str(target)),
                chat_username=getattr(entity, "username", None),
                chat_type=chat_type,
                account=account,
            )
        except Exception:
            pass

    return {
        "success": True,
        "message_id": msg.id,
        "chat_id": getattr(entity, "id", None),
        "date": msg.date.isoformat() if msg.date else None,
        "text": msg.text,
        "typing_delay_seconds": round(delay, 2)
    }


async def forward_messages(
    from_chat: str,
    message_ids: List[int],
    to_chat: str,
    topic_id: Optional[int] = None,
    drop_author: bool = False,
    silent: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """Forward messages between any Telegram groups, channels, or chats with optional topic targeting and author stripping."""
    client = await telegram_client.get_client(account)
    from_entity = await telegram_client.resolve_entity(client, from_chat)
    to_entity = await telegram_client.resolve_entity(client, to_chat)

    kwargs: Dict[str, Any] = {}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)
    if drop_author:
        kwargs["drop_author"] = True
    if silent:
        kwargs["silent"] = True

    forwarded = await client.forward_messages(to_entity, message_ids, from_entity, **kwargs)
    fwd_ids = [m.id for m in forwarded] if isinstance(forwarded, list) else [forwarded.id]
    return {
        "success": True,
        "from_chat": str(from_chat),
        "to_chat": str(to_chat),
        "topic_id": topic_id,
        "drop_author": drop_author,
        "forwarded_count": len(fwd_ids),
        "forwarded_ids": fwd_ids
    }


async def delete_messages(
    chat_id: str,
    message_ids: List[int],
    revoke: bool = True,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    await client.delete_messages(entity, message_ids, revoke=revoke)
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "deleted_count": len(message_ids),
        "deleted_ids": message_ids
    }


async def mark_as_read(
    chat_id: str,
    max_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    if max_id:
        await client.send_read_acknowledge(entity, max_id=int(max_id))
    else:
        await client.send_read_acknowledge(entity)

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "max_id": max_id
    }


async def get_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    use_cache_only: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    if use_cache_only and get_local_history:
        try:
            local_msgs = get_local_history(chat_id=chat_id, limit=limit, offset_id=offset_id, account=account)
            return {
                "chat_id": chat_id,
                "count": len(local_msgs),
                "messages": local_msgs,
                "source": "local_sqlite"
            }
        except Exception as e:
            return {"chat_id": chat_id, "count": 0, "messages": [], "source": "local_sqlite", "error": str(e)}

    client = await telegram_client.get_client(account)
    try:
        entity = await telegram_client.resolve_entity(client, chat_id)
        chat_type = "user" if isinstance(entity, User) else ("channel" if getattr(entity, "broadcast", False) else "group")
        chat_username = getattr(entity, "username", None)
        chat_title = getattr(entity, "title", None) or getattr(entity, "first_name", str(chat_id))
        messages = []
        async for msg in client.iter_messages(entity, limit=limit, offset_id=offset_id):
            sender_id = msg.sender_id
            topic_id = None
            if hasattr(msg, "reply_to") and msg.reply_to and getattr(msg.reply_to, "forum_topic", False):
                topic_id = msg.reply_to.reply_to_msg_id

            m_item = {
                "id": msg.id,
                "sender_id": sender_id,
                "text": msg.text or "",
                "date": msg.date.isoformat() if msg.date else None,
                "is_reply": bool(msg.reply_to),
                "reply_to_msg_id": msg.reply_to.reply_to_msg_id if msg.reply_to else None,
                "topic_id": topic_id,
                "media_type": type(msg.media).__name__ if msg.media else None
            }
            messages.append(m_item)
            sender_name = "Me" if msg.out else None
            if not sender_name:
                sender_obj = getattr(msg, "sender", None)
                if sender_obj:
                    sender_name = getattr(sender_obj, "username", None) or getattr(sender_obj, "first_name", None)

            if store_message:
                try:
                    store_message(
                        msg_id=msg.id,
                        chat_id=str(getattr(entity, "id", chat_id)),
                        sender_id=str(sender_id) if sender_id else None,
                        sender_name=sender_name,
                        text=msg.text or "",
                        timestamp=msg.date,
                        is_outgoing=bool(msg.out),
                        reply_to_msg_id=m_item["reply_to_msg_id"],
                        topic_id=topic_id,
                        media_type=m_item["media_type"],
                        chat_title=chat_title,
                        chat_username=chat_username,
                        chat_type=chat_type,
                        account=account,
                    )
                except Exception:
                    pass

        return {
            "chat_id": getattr(entity, "id", None),
            "count": len(messages),
            "messages": messages,
            "source": "telegram_cloud"
        }
    except Exception as e:
        # Fallback to local SQLite cache if cloud fetch is rate-limited or offline
        if get_local_history:
            try:
                local_msgs = get_local_history(chat_id=chat_id, limit=limit, offset_id=offset_id, account=account)
                if local_msgs:
                    return {
                        "chat_id": chat_id,
                        "count": len(local_msgs),
                        "messages": local_msgs,
                        "source": "local_sqlite_fallback",
                        "cloud_error": str(e)
                    }
            except Exception:
                pass
        raise e


async def search_messages(
    chat_id: str,
    query: str,
    limit: int = 20,
    use_cache_only: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    if use_cache_only and search_local_messages:
        try:
            local_res = search_local_messages(query=query, chat_id=chat_id, limit=limit, account=account)
            return {
                "query": query,
                "count": len(local_res),
                "messages": local_res,
                "source": "local_sqlite"
            }
        except Exception as e:
            return {"query": query, "count": 0, "messages": [], "source": "local_sqlite", "error": str(e)}

    client = await telegram_client.get_client(account)
    try:
        entity = await telegram_client.resolve_entity(client, chat_id)
        results = []
        async for msg in client.iter_messages(entity, search=query, limit=limit):
            results.append({
                "id": msg.id,
                "sender_id": msg.sender_id,
                "text": msg.text or "",
                "date": msg.date.isoformat() if msg.date else None,
                "media_type": type(msg.media).__name__ if msg.media else None
            })

        return {
            "query": query,
            "count": len(results),
            "messages": results,
            "source": "telegram_cloud"
        }
    except Exception as e:
        # Fallback to local SQLite search if cloud rate-limited
        if search_local_messages:
            try:
                local_res = search_local_messages(query=query, chat_id=chat_id, limit=limit, account=account)
                if local_res:
                    return {
                        "query": query,
                        "count": len(local_res),
                        "messages": local_res,
                        "source": "local_sqlite_fallback",
                        "cloud_error": str(e)
                    }
            except Exception:
                pass
        raise e


async def react_to_message(
    chat_id: str,
    message_id: int,
    reaction: str = "👍",
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    reaction_obj = [ReactionEmoji(emoticon=reaction)] if reaction else []
    await client(SendReactionRequest(
        peer=entity,
        msg_id=int(message_id),
        reaction=reaction_obj
    ))

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "message_id": message_id,
        "reaction": reaction
    }


async def set_typing(
    chat_id: str,
    action: str = "typing",
    duration: float = 3.0,
    account: str = "default"
) -> Dict[str, Any]:
    """Simulate human typing or recording presence in Telegram: 'typing', 'record-audio', 'upload-photo', 'upload-document'."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    valid_actions = {
        "typing": "typing",
        "record-audio": "record-audio",
        "recording": "record-audio",
        "upload-photo": "upload-photo",
        "upload-document": "upload-document",
        "document": "upload-document"
    }
    act = valid_actions.get(action.lower().strip(), "typing")

    async with client.action(entity, act):
        await asyncio.sleep(min(max(duration, 0.5), 10.0))

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "action": act,
        "duration": duration
    }


async def pin_message(
    chat_id: str,
    message_id: int,
    notify: bool = False,
    account: str = "default"
) -> Dict[str, Any]:
    """Pin an important message in a Telegram group, channel, or supergroup."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    await client.pin_message(entity, int(message_id), notify=notify)
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "message_id": message_id,
        "pinned": True,
        "notify": notify
    }


async def unpin_message(
    chat_id: str,
    message_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Unpin a specific message or unpin all messages in a Telegram chat."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    mid = int(message_id) if message_id is not None else None
    await client.unpin_message(entity, mid)
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "unpinned_message_id": mid
    }


async def send_file(
    chat_id: str,
    file_path: str,
    caption: str = "",
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Send document, photo, video, or audio file to a chat with optional caption and topic_id."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    kwargs = {}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)

    msg = await client.send_file(entity, file_path, caption=caption, **kwargs)
    return {
        "success": True,
        "message_id": msg.id,
        "chat_id": getattr(entity, "id", None),
        "file_path": file_path,
        "caption": caption
    }


async def download_media(
    chat_id: str,
    message_id: int,
    output_dir: Optional[str] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Download photo, video, audio voice note, or document attachment from a message to local disk."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    msg = await client.get_messages(entity, ids=int(message_id))
    if not msg or not msg.media:
        return {"success": False, "error": "Message contains no media attachment"}

    target_dir = output_dir or os.path.join(os.path.dirname(__file__), "..", "..", "store", "telegram_downloads")
    os.makedirs(target_dir, exist_ok=True)
    saved_path = await client.download_media(msg, file=target_dir)
    return {
        "success": True,
        "message_id": message_id,
        "chat_id": getattr(entity, "id", None),
        "file_path": saved_path,
        "media_type": type(msg.media).__name__
    }


async def create_poll(
    chat_id: str,
    question: str,
    options: List[str],
    is_quiz: bool = False,
    correct_option_id: Optional[int] = None,
    explanation: Optional[str] = None,
    multiple_choice: bool = False,
    topic_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Create an interactive Telegram poll or quiz question with multiple choice options."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    answers = [
        PollAnswer(text=TextWithEntities(text=opt, entities=[]), option=bytes([i]))
        for i, opt in enumerate(options)
    ]
    poll_id = random.randint(100000, 999999999)
    poll = Poll(
        id=poll_id,
        question=TextWithEntities(text=question, entities=[]),
        answers=answers,
        hash=0,
        quiz=is_quiz,
        multiple_choice=multiple_choice,
        closed=False
    )
    media = InputMediaPoll(poll=poll)
    if is_quiz and correct_option_id is not None:
        media.correct_answers = [bytes([int(correct_option_id)])]
        if explanation:
            media.solution = explanation

    kwargs = {}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)

    msg = await client.send_message(entity, file=media, **kwargs)
    return {
        "success": True,
        "message_id": msg.id,
        "poll_id": poll_id,
        "question": question,
        "options_count": len(options),
        "is_quiz": is_quiz
    }


async def edit_message(
    chat_id: str,
    message_id: int,
    text: str,
    account: str = "default"
) -> Dict[str, Any]:
    """Edit the text of an existing message previously sent in a chat."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    msg = await client.edit_message(entity, int(message_id), text=text)
    return {
        "success": True,
        "message_id": msg.id,
        "chat_id": str(chat_id),
        "text": msg.text,
        "date": msg.date.isoformat() if msg.date else None,
        "account": account
    }


async def transcribe_voice(
    chat_id: str,
    message_id: int,
    account: str = "default"
) -> Dict[str, Any]:
    """Transcribe a voice note or audio/video message in Telegram into text using Groq Whisper (Whisper Large v3 Turbo with multi-key round-robin rotation and RPM tracking)."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    # 1. Download voice note / audio file to local disk
    msg = await client.get_messages(entity, ids=int(message_id))
    if not msg or not msg.media:
        return {"success": False, "error": "Message contains no voice note or audio attachment"}

    target_dir = os.path.join(os.path.dirname(__file__), "..", "..", "store", "telegram_downloads")
    os.makedirs(target_dir, exist_ok=True)
    saved_path = await client.download_media(msg, file=target_dir)

    # 2. Transcribe using Groq Whisper (Round-Robin Multi-Key Pool with RPM rate limiting)
    logger_err = None
    if groq_transcriber:
        try:
            res = await groq_transcriber.transcribe_audio_file(saved_path)
            if res.get("success"):
                return {
                    "success": True,
                    "chat_id": str(chat_id),
                    "message_id": int(message_id),
                    "text": res.get("text", ""),
                    "provider": "groq_whisper",
                    "model": res.get("model", "whisper-large-v3-turbo"),
                    "key_used": res.get("key_used"),
                    "file_name": res.get("file_name"),
                    "account": account
                }
            else:
                logger_err = res.get("error")
        except Exception as e:
            logger_err = str(e)

    # 3. Fallback: Telegram native transcription (if available)
    try:
        from telethon.tl.functions.messages import TranscribeAudioRequest
        input_peer = await client.get_input_entity(entity)
        native_res = await client(TranscribeAudioRequest(peer=input_peer, msg_id=int(message_id)))
        if hasattr(native_res, "text") and native_res.text:
            return {
                "success": True,
                "chat_id": str(chat_id),
                "message_id": int(message_id),
                "text": native_res.text,
                "provider": "telegram_native",
                "account": account
            }
    except Exception:
        pass

    return {
        "success": True,
        "chat_id": str(chat_id),
        "message_id": int(message_id),
        "text": getattr(msg, "text", "") or "",
        "audio_file": saved_path,
        "downloaded_file": saved_path,
        "provider": "download_only",
        "message": f"Audio file downloaded successfully. Speech-to-text was skipped or failed: {logger_err}"
    }


async def get_transcriber_pool_status() -> Dict[str, Any]:
    """Inspect active Groq API keys, current RPM requests, and rate limit cooldown health."""
    if not groq_transcriber:
        return {"success": False, "error": "groq_transcriber module not available"}
    try:
        return {
            "success": True,
            "total_keys": len(groq_transcriber.get_pool_status()),
            "keys": groq_transcriber.get_pool_status()
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
