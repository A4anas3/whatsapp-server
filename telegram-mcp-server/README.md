# Telegram MCP Server (`telegram-mcp-server/`)

## What is this?

This is the **Python MCP (Model Context Protocol) server** for Telegram.

It defines all the `telegram_*` tools that AI agents — Claude Desktop, Cursor IDE, Antigravity IDE — can call to send messages, manage groups, search contacts, handle media, and more on a real Telegram user account.

Unlike the WhatsApp setup, **there is no separate bridge process here**. This server talks to Telegram directly using [**Telethon**](https://github.com/LonamiWebs/Telethon) — a mature Python MTProto client library that implements the full Telegram protocol natively in Python.

---

## How it fits in the system

```
        AI Agent
   (Claude / Cursor / etc.)
           │
           │  Standard MCP protocol (stdio)
           ▼
  ┌──────────────────────────────────────┐
  │        THIS FOLDER                   │
  │  main.py         ← MCP tool defs    │
  │  tools/          ← tool logic       │
  │  telegram_client.py  ← Telethon     │
  │  message_store.py    ← SQLite       │
  │  config.py           ← env vars     │
  └──────────────┬───────────────────────┘
                 │
                 │  Telegram MTProto protocol
                 │  (encrypted, official)
                 ▼
         Telegram Servers
   (DMs, Groups, Supergroups, Channels,
    Forum Topics, Bots, Polls)
```

> No Go bridge. No separate process. **One Python server** talks directly to Telegram.

---

## Architecture: No Bridge Needed

| | WhatsApp | Telegram |
|---|---|---|
| Protocol library | Go (whatsmeow) | Python (Telethon) |
| Separate bridge? | ✅ Yes — Go process needed | ❌ No — Python speaks MTProto directly |
| Auth method | QR code scan | Phone number + OTP (first run) |
| Session storage | `bridge/store/whatsapp.db` | `store/telegram/*.session` |
| Real-time messages | Webhook from Go bridge | Telethon event handler → SQLite |

---

## Files

| File | Role |
|------|------|
| `main.py` | **All MCP tool definitions** — ~55 `@mcp.tool()` decorated async functions |
| `telegram_client.py` | **Telethon client manager** — creates/caches MTProto connections, handles multi-account, auto-fallback |
| `message_store.py` | **SQLite persistence** — auto-saves all incoming/outgoing messages locally for fast search without hitting Telegram's rate limits |
| `config.py` | **Configuration** — loads all env vars, session paths, multi-account settings |
| `tools/messaging.py` | Send, edit, forward, delete, react, pin, file, poll, transcribe |
| `tools/dialogs.py` | List chats and get chat info |
| `tools/groups.py` | Group/channel/forum creation, participant management, moderation |
| `tools/contacts.py` | Search contacts, user profile, block/unblock |
| `tools/bot.py` | Official Bot API tools — post, document, pin, interact |

---

## MCP Tools (what AI agents can call)

### 📨 Core Messaging & Media
| Tool | What it does |
|------|-------------|
| `telegram_send_message` | Send text or media to any DM, group, channel, or forum topic |
| `telegram_send_file` | Send a document, photo, audio, or video file |
| `telegram_download_media` | Download media from a message to local disk |
| `telegram_edit_message` | Edit the text of a previously sent message |
| `telegram_delete_message` | Delete one or more messages |
| `telegram_forward_messages` | Forward messages from one chat to another |
| `telegram_react_to_message` | Add or remove an emoji reaction |
| `telegram_pin_message` | Pin a message in a chat |
| `telegram_unpin_message` | Unpin a message |
| `telegram_mark_as_read` | Mark all messages in a chat as read |
| `telegram_set_typing` | Broadcast typing presence |
| `telegram_create_poll` | Create a poll in a group or channel |
| `telegram_transcribe_voice` | Transcribe a Telegram voice message to text via Groq Whisper |

### 💬 Conversations & History
| Tool | What it does |
|------|-------------|
| `telegram_list_dialogs` | List all chats, groups, and channels |
| `telegram_get_history` | Retrieve message history from any chat |
| `telegram_search_messages` | Search messages by keyword across chats |

### 🧵 Forum Topics (Supergroups)
| Tool | What it does |
|------|-------------|
| `telegram_create_forum_topic` | Create a new topic thread in a forum supergroup |
| `telegram_edit_forum_topic` | Rename or change icon of a topic |
| `telegram_get_forum_topics` | List all topics in a forum supergroup |

### 👥 Group & Channel Administration
| Tool | What it does |
|------|-------------|
| `telegram_create_group` | Create a new Telegram group |
| `telegram_create_channel` | Create a new channel or supergroup |
| `telegram_get_chat_info` | Get metadata and member info for any chat |
| `telegram_get_invite_link` | Get or generate a group/channel invite link |
| `telegram_manage_participants` | Add, remove, promote, or demote members |
| `telegram_ban_and_clean_spammer` | 1-click: delete spam + ban user |
| `telegram_set_chat_title` | Rename a group or channel |
| `telegram_set_chat_topic` | Update group/channel description |
| `telegram_set_chat_photo` | Update group/channel profile picture |
| `telegram_join_channel` | Join a public channel or group by username/link |
| `telegram_leave_chat` | Leave a group or channel |
| `telegram_mute_chat` | Mute notifications for a chat |
| `telegram_unmute_chat` | Unmute notifications for a chat |

### 🔍 Contacts & Profile
| Tool | What it does |
|------|-------------|
| `telegram_search_contacts` | Search saved contacts by name or username |
| `telegram_get_me` | Get your own account profile info |
| `telegram_get_user_profile` | Get profile info for any user |
| `telegram_block_user` | Block a user |
| `telegram_unblock_user` | Unblock a user |

### 🤖 Bot API Tools
| Tool | What it does |
|------|-------------|
| `telegram_bot_send_post` | Send a formatted post via the official bot token |
| `telegram_bot_send_document` | Send a document via the bot |
| `telegram_bot_pin_message` | Pin a message via the bot |
| `telegram_interact_with_bot` | Send a message or click buttons on any Telegram bot |

### 📁 Media Bundle & File Tools
| Tool | What it does |
|------|-------------|
| `telegram_get_media_bundle` | Fetch multiple media files from a chat in one call |
| `telegram_get_media_file` | Get a specific media file by message ID |
| `telegram_extract_pdf_text` | Extract text content from a PDF sent in Telegram |
| `telegram_upload_media_file` | Upload a local file to Telegram |
| `telegram_send_server_file` | Send a file already on the server by path |

### ⚙️ System & Maintenance
| Tool | What it does |
|------|-------------|
| `telegram_get_status` | Check account connection health and session info |
| `telegram_cleanup_messages` | Purge messages older than N days from local SQLite |

### 🔁 Action Routers (convenience)
| Tool | What it does |
|------|-------------|
| `telegram_message_action` | Route: delete / react / pin / edit / forward / mark_read on a message |
| `telegram_manage_chat` | Route: all group/channel admin actions in one call |
| `telegram_user_settings` | Route: block / unblock / get profile / search contacts |

---

## Multi-Account Support

The server supports **two Telegram accounts** simultaneously:

```python
# In any tool call, pass account= to choose which account to use
telegram_send_message(target="@someone", text="hello", account="default")    # Account 1
telegram_send_message(target="@someone", text="hello", account="account_2")  # Account 2
```

If Account 1 is not authorized, it **automatically falls back** to Account 2.

---

## Message Store (SQLite — No FloodWait)

`message_store.py` runs a **real-time Telethon event listener** that saves every message to a local SQLite DB at `store/telegram/messages.db`.

This solves a critical problem: Telegram aggressively rate-limits (FloodWait) repeated `GetHistory` API calls. By storing everything locally, the `get_history` and `search_messages` tools query **SQLite instantly** instead of hitting Telegram's servers every time.

```
Incoming Telegram message
         │
         ▼ (Telethon event handler)
  message_store.py
         │
         ▼
  store/telegram/messages.db  ← instant local search
```

Messages are auto-purged after **30 days** by default (configurable via `TELEGRAM_MESSAGE_RETENTION_DAYS`).

---

## Authentication (First Run)

Telegram uses **phone number + OTP** authentication, not QR codes.

On first run, if no valid `.session` file exists, Telethon will prompt:
```
Enter your phone number: +91XXXXXXXXXX
Enter the code you received: 12345
```

After that, the session is saved to `store/telegram/<session_name>.session` and **never needs re-auth** unless the session is revoked from another device.

---

## Running the server

**Standalone (Telegram only):**
```bash
cd telegram-mcp-server/
python main.py
# or with uv:
uv run main.py
```

**Via unified hub (WhatsApp + Telegram combined):**
```bash
# From the root MCP-Servers/ directory
python unified_mcp.py
```

**MCP client config (Claude Desktop / Cursor):**
```json
{
  "mcpServers": {
    "telegram": {
      "command": "python",
      "args": ["b:/MCP-Servers/telegram-mcp-server/main.py"]
    }
  }
}
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in your values:

| Variable | Required | Description |
|----------|----------|-------------|
| `TELEGRAM_API_ID` | ✅ | Your API ID from [my.telegram.org/apps](https://my.telegram.org/apps) |
| `TELEGRAM_API_HASH` | ✅ | Your API hash from my.telegram.org |
| `TELEGRAM_SESSION_NAME` | Optional | Session filename (default: `agent_session`) |
| `TELEGRAM_SESSION_DIR` | Optional | Where `.session` files are stored (default: `../store/telegram`) |
| `TELEGRAM_SESSION_STRING` | Optional | String session alternative (for cloud/memory sessions) |
| `TELEGRAM_API_ID_2` | Optional | API ID for second account |
| `TELEGRAM_API_HASH_2` | Optional | API hash for second account |
| `TELEGRAM_SESSION_NAME_2` | Optional | Session name for second account |
| `TELEGRAM_BOT_TOKEN` | Optional | Official bot token for `telegram_bot_*` tools |
| `TELEGRAM_MESSAGE_RETENTION_DAYS` | Optional | Auto-purge messages older than N days (default: `30`) |
| `GROQ_API_KEY` | Optional | Groq API key for Whisper voice transcription |

---

## Dependencies

```toml
# pyproject.toml
telethon>=1.36.0      # Telegram MTProto client (replaces the Go bridge)
mcp[cli]>=1.6.0       # FastMCP framework
pydantic>=2.0.0       # Data validation
python-dotenv>=1.0.0  # .env loading
cryptography>=41.0.0  # Session encryption
pillow>=10.0.0        # Image processing for media tools
```
