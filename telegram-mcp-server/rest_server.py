#!/usr/bin/env python3
"""
Telegram REST API Server
━━━━━━━━━━━━━━━━━━━━━━━━
Provides a standard HTTP REST API for Telegram, enabling AnythingMCP and web tools
to interact with Telegram directly via OpenAPI.

Endpoints:
  • GET  /api/telegram/dialogs     - List dialogs/chats
  • GET  /api/telegram/messages    - Get message history
  • POST /api/telegram/send        - Send text message
  • POST /api/telegram/react       - React with emoji
  • POST /api/telegram/delete      - Delete messages
  • POST /api/telegram/mark-read   - Mark as read
  • GET  /api/telegram/contacts    - Search contacts
  • GET  /api/telegram/me          - Get account profile
  • GET  /api/telegram/auth/status - Auth check

Runs on port 8081 by default.
"""
import os
import sys
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Ensure telegram-mcp-server is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import telegram_client
from tools.messaging import (
    send_message as _send_msg,
    get_history as _get_hist,
    delete_messages as _del_msgs,
    react_to_message as _react_msg,
    mark_as_read as _mark_read,
    create_poll as _create_poll,
)
from tools.dialogs import list_dialogs as _list_dialogs, get_chat_info as _get_chat_info
from tools.contacts import search_contacts as _search_contacts, get_me as _get_me

app = FastAPI(
    title="Telegram REST API",
    version="1.0.0",
    description="REST API for Telegram tools in AnythingMCP"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── DTOs ─────────────────────────────────────────────────────────────────────

class SendMessageReq(BaseModel):
    target: str
    message: str
    reply_to: Optional[int] = None
    topic_id: Optional[int] = None
    account: Optional[str] = "default"

class ReactReq(BaseModel):
    target: str
    message_id: int
    reaction: Optional[str] = None
    account: Optional[str] = "default"

class DeleteReq(BaseModel):
    target: str
    message_ids: List[int]
    revoke: Optional[bool] = True
    account: Optional[str] = "default"

class MarkReadReq(BaseModel):
    target: str
    max_id: Optional[int] = None
    account: Optional[str] = "default"

# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/api/telegram/auth/status", summary="Check connection health")
async def auth_status(account: str = "default"):
    try:
        client = await telegram_client.get_client(account)
        authorized = await client.is_user_authorized()
        me = await client.get_me() if authorized else None
        return {
            "connected": client.is_connected(),
            "logged_in": authorized,
            "account": account,
            "user": {
                "id": me.id if me else None,
                "first_name": me.first_name if me else None,
                "phone": me.phone if me else None,
                "username": me.username if me else None,
            } if me else None
        }
    except Exception as e:
        return {"connected": False, "logged_in": False, "error": str(e)}

@app.get("/api/telegram/dialogs", summary="List Telegram dialogs/chats")
async def list_dialogs(limit: int = Query(30), query: Optional[str] = Query(None), account: str = Query("default")):
    try:
        res = await _list_dialogs(limit=limit, search_query=query, account=account)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/telegram/messages", summary="Get message history")
async def get_messages(target: str = Query(...), limit: int = Query(20), query: Optional[str] = Query(None), account: str = Query("default")):
    try:
        res = await _get_hist(target=target, limit=limit, search_query=query, account=account)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/telegram/send", summary="Send Telegram message")
async def send_message(req: SendMessageReq):
    try:
        res = await _send_msg(
            target=req.target,
            text=req.message,
            reply_to_msg_id=req.reply_to,
            topic_id=req.topic_id,
            account=req.account or "default"
        )
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/telegram/react", summary="React to a message")
async def react_message(req: ReactReq):
    try:
        res = await _react_msg(
            target=req.target,
            msg_id=req.message_id,
            reaction=req.reaction,
            account=req.account or "default"
        )
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/telegram/delete", summary="Delete/revoke messages")
async def delete_messages(req: DeleteReq):
    try:
        res = await _del_msgs(
            target=req.target,
            message_ids=req.message_ids,
            revoke=req.revoke if req.revoke is not None else True,
            account=req.account or "default"
        )
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/telegram/mark-read", summary="Mark messages as read")
async def mark_read(req: MarkReadReq):
    try:
        res = await _mark_read(
            target=req.target,
            max_id=req.max_id,
            account=req.account or "default"
        )
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/telegram/contacts", summary="Search contacts")
async def search_contacts(query: str = Query(""), limit: int = Query(50), account: str = Query("default")):
    try:
        res = await _search_contacts(query=query, limit=limit, account=account)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/telegram/me", summary="Get current account profile")
async def get_me(account: str = Query("default")):
    try:
        res = await _get_me(account=account)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/telegram/chat-info", summary="Get chat or channel info")
async def get_chat_info(target: str = Query(...), account: str = Query("default")):
    try:
        res = await _get_chat_info(target=target, account=account)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8081"))
    print(f"Starting Telegram REST Server on port {port}...")
    uvicorn.run("rest_server:app", host="0.0.0.0", port=port, reload=False)
