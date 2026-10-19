import os
import random
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from telethon.tl.types import User, Channel, Chat, ReactionEmoji
from telethon.tl.functions.messages import (
    SendReactionRequest,
    UpdatePinnedMessageRequest,
)
import telegram_client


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
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    from_entity = await telegram_client.resolve_entity(client, from_chat)
    to_entity = await telegram_client.resolve_entity(client, to_chat)

    forwarded = await client.forward_messages(to_entity, message_ids, from_entity)
    fwd_ids = [m.id for m in forwarded] if isinstance(forwarded, list) else [forwarded.id]
    return {
        "success": True,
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
        "deleted_ids": message_ids,
        "revoked_for_everyone": revoke
    }


async def get_history(
    chat_id: str,
    limit: int = 20,
    offset_id: int = 0,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    messages = []
    async for msg in client.iter_messages(entity, limit=limit, offset_id=offset_id):
        sender_id = msg.sender_id
        messages.append({
            "id": msg.id,
            "sender_id": sender_id,
            "text": msg.text or "",
            "date": msg.date.isoformat() if msg.date else None,
            "is_reply": bool(msg.reply_to),
            "reply_to_msg_id": msg.reply_to.reply_to_msg_id if msg.reply_to else None,
            "media_type": type(msg.media).__name__ if msg.media else None
        })

    return {
        "chat_id": getattr(entity, "id", None),
        "count": len(messages),
        "messages": messages
    }


async def search_messages(
    chat_id: str,
    query: str,
    limit: int = 20,
    account: str = "default"
) -> Dict[str, Any]:
    client = await telegram_client.get_client(account)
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
        "messages": results
    }


async def mark_as_read(
    chat_id: str,
    max_id: Optional[int] = None,
    message_ids: Optional[List[int]] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Mark incoming messages in Telegram as read, triggering double ticks (seen) for the sender.
    
    If message_ids is given, marks those specific messages.
    If max_id is given, marks all messages up to that ID.
    If neither is given, marks all unread messages in the chat as read.
    """
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    
    if message_ids:
        await client.send_read_acknowledge(entity, message=message_ids)
    elif max_id:
        await client.send_read_acknowledge(entity, max_id=max_id)
    else:
        await client.send_read_acknowledge(entity)

    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "max_id": max_id,
        "message_ids": message_ids,
        "status": "marked_as_read (double ticks sent)"
    }


async def react_to_message(
    chat_id: str,
    message_id: int,
    emoji: str = "👍",
    account: str = "default"
) -> Dict[str, Any]:
    """React with an emoji (e.g. 👍, ❤️, 🔥, 🚀) to any Telegram message, or pass emoji='' to remove."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    clean_emoji = (emoji or "").strip()
    reaction_list = [ReactionEmoji(emoticon=clean_emoji)] if clean_emoji else []

    await client(SendReactionRequest(
        peer=entity,
        msg_id=int(message_id),
        reaction=reaction_list
    ))
    return {
        "success": True,
        "chat_id": getattr(entity, "id", None),
        "message_id": message_id,
        "reaction": clean_emoji or "removed"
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
        "pinned_message_id": message_id,
        "notify": notify
    }


async def unpin_message(
    chat_id: str,
    message_id: Optional[int] = None,
    account: str = "default"
) -> Dict[str, Any]:
    """Unpin a message in a Telegram chat or unpin all pinned messages if message_id is None."""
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
    """Send an image, PDF document, voice audio, or file attachment to a Telegram chat with caption."""
    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Local file not found: {file_path}")

    kwargs: Dict[str, Any] = {"caption": caption}
    if topic_id:
        kwargs["reply_to"] = int(topic_id)

    msg = await client.send_file(entity, file_path, **kwargs)
    return {
        "success": True,
        "message_id": msg.id,
        "chat_id": getattr(entity, "id", None),
        "file_name": os.path.basename(file_path),
        "date": msg.date.isoformat() if msg.date else None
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
    from telethon.tl.types import Poll, PollAnswer, InputMediaPoll, TextWithEntities
    import random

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
    """Transcribe a voice note or video message in Telegram into text using native Telegram transcription or Whisper."""
    from telethon.tl.functions.messages import TranscribeAudioRequest

    client = await telegram_client.get_client(account)
    entity = await telegram_client.resolve_entity(client, chat_id)
    input_peer = await client.get_input_entity(entity)

    # 1. Attempt native Telegram server-side speech-to-text
    try:
        res = await client(TranscribeAudioRequest(peer=input_peer, msg_id=int(message_id)))
        if hasattr(res, "text") and res.text:
            return {
                "success": True,
                "chat_id": str(chat_id),
                "message_id": int(message_id),
                "text": res.text,
                "provider": "telegram_native",
                "account": account
            }
    except Exception:
        pass

    # 2. Download audio file to local disk
    msg = await client.get_messages(entity, ids=int(message_id))
    if not msg or not msg.media:
        return {"success": False, "error": "Message contains no voice or audio attachment"}

    target_dir = os.path.join(os.path.dirname(__file__), "..", "..", "store", "telegram_downloads")
    os.makedirs(target_dir, exist_ok=True)
    saved_path = await client.download_media(msg, file=target_dir)

    openai_key = os.environ.get("OPENAI_API_KEY")
    groq_key = os.environ.get("GROQ_API_KEY")

    if groq_key:
        try:
            import httpx
            with open(saved_path, "rb") as f:
                files = {"file": (os.path.basename(saved_path), f.read())}
                data = {"model": "whisper-large-v3"}
                headers = {"Authorization": f"Bearer {groq_key}"}
                r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", files=files, data=data, headers=headers, timeout=30)
                if r.status_code == 200:
                    return {
                        "success": True,
                        "chat_id": str(chat_id),
                        "message_id": int(message_id),
                        "text": r.json().get("text", ""),
                        "provider": "groq_whisper",
                        "downloaded_file": saved_path,
                        "account": account
                    }
        except Exception:
            pass

    if openai_key:
        try:
            import httpx
            with open(saved_path, "rb") as f:
                files = {"file": (os.path.basename(saved_path), f.read())}
                data = {"model": "whisper-1"}
                headers = {"Authorization": f"Bearer {openai_key}"}
                r = httpx.post("https://api.openai.com/v1/audio/transcriptions", files=files, data=data, headers=headers, timeout=30)
                if r.status_code == 200:
                    return {
                        "success": True,
                        "chat_id": str(chat_id),
                        "message_id": int(message_id),
                        "text": r.json().get("text", ""),
                        "provider": "openai_whisper",
                        "downloaded_file": saved_path,
                        "account": account
                    }
        except Exception:
            pass

    return {
        "success": True,
        "chat_id": str(chat_id),
        "message_id": int(message_id),
        "text": getattr(msg, "text", "") or "",
        "downloaded_file": saved_path,
        "note": "Native transcription requires Telegram Premium or OPENAI_API_KEY / GROQ_API_KEY for Whisper. Audio file downloaded successfully."
    }


