# Unified Messaging Hub (WhatsApp & Telegram MCP Server)

[![CI/CD Deployment](https://github.com/A4anas3/whatsapp-server/actions/workflows/deploy.yml/badge.svg)](https://github.com/A4anas3/whatsapp-server/actions/workflows/deploy.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A modular, production-grade messaging gateway and **Model Context Protocol (MCP)** server for personal and business **WhatsApp** and **Telegram** automation.

Connects AI models and agents (**Claude Desktop**, **Cursor IDE**, **Antigravity IDE**, **ChatGPT Custom GPTs**, and **LangChain / AutoGen**) directly to live WhatsApp and Telegram accounts with full support for direct messaging (DMs), group administration, channel broadcasts, media handling, and real-time event webhooks.

---

## 🌟 Architecture Overview

```
whatsapp-server/
├── whatsapp-bridge/        # Go whatsmeow WhatsApp Multi-Device REST bridge (:8080)
├── whatsapp-mcp-server/    # Dedicated FastMCP server for WhatsApp tools
├── telegram-mcp-server/    # Dedicated FastMCP server for Telegram accounts (Telethon)
├── unified_mcp.py          # Unified FastMCP entrypoint (WhatsApp + Telegram combined)
├── store/                  # Persistent SQLite DBs & Telethon .session files (gitignored)
│   ├── whatsapp.db         # whatsmeow session and message store
│   └── telegram/           # Telethon user account sessions (.session)
├── Dockerfile              # Multi-stage container (Go bridge + Python FastMCP)
├── docker-compose.yml      # Orchestration with persistent volume mounts
└── .github/workflows/      # Automated CI/CD build & Azure VM deployment
```

---

## ⚡ How the MCP Connection Works

The **Model Context Protocol (MCP)** is an open standard that enables AI assistants to discover and execute tools securely. This repository implements **FastMCP** (Python) and communicates with both messaging platforms through dedicated subsystem engines:

```
                                  ┌──────────────────────────────────────────────┐
                                  │                  AI AGENTS                   │
                                  │   Claude Desktop • Cursor • Antigravity IDE  │
                                  └──────────────────────┬───────────────────────┘
                                                         │
                                        Standard Input / Output (stdio IPC)
                                                         │
                                  ┌──────────────────────▼───────────────────────┐
                                  │          unified_mcp.py (FastMCP)            │
                                  │    • whatsapp_* tools   • telegram_* tools   │
                                  └──────────┬────────────────────────┬──────────┘
                                             │                        │
                         Internal Python API │                        │ Async MTProto (Telethon)
                                             ▼                        ▼
                              ┌────────────────────────────┐   ┌───────────────────────────┐
                              │    whatsapp-mcp-server     │   │    telegram-mcp-server    │
                              │       (FastMCP Tools)      │   │   (Telethon User Client)  │
                              └──────────────┬─────────────┘   └─────────────┬─────────────┘
                                             │                               │
                                  Async HTTP │ (localhost:8080)              │ MTProto Encrypted
                                             ▼                               ▼
                              ┌────────────────────────────┐   ┌───────────────────────────┐
                              │       whatsapp-bridge      │   │  Telegram MTProto Servers │
                              │    (Go whatsmeow Daemon)   │   │(DMs, Groups, Supergroups) │
                              └──────────────┬─────────────┘   └───────────────────────────┘
                                             │
                                   WebSocket │ Multi-Device
                                             ▼
                              ┌────────────────────────────┐
                              │  WhatsApp Official Servers │
                              │(Groups, DMs, Communities)  │
                              └────────────────────────────┘
```

### 1. Unified Namespace (No Tool Confusion)
When cross-channel agents connect to `unified_mcp.py`, every tool uses an unambiguous prefix:
- **`whatsapp_*`**: Explicitly targets WhatsApp chats, groups, contacts, and media.
- **`telegram_*`**: Explicitly targets Telegram private chats, supergroups, topics, and channels.
This namespace separation prevents LLM hallucination and accidental cross-posting.

### 2. Standalone vs Unified Modes
- **Option 1 (Unified)**: Run `unified_mcp.py` to give the AI agent full access to both WhatsApp and Telegram.
- **Option 2 (Telegram-Only)**: Run `telegram-mcp-server/main.py` if the agent only requires Telegram actions.
- **Option 3 (WhatsApp-Only)**: Run `whatsapp-mcp-server/main.py` if the agent only requires WhatsApp actions.

---

## 📱 Telegram MCP Connection (Telethon)

### How It Operates Under the Hood
1. **Direct User-Bot Client**: Operates using **Telethon** with MTProto user credentials (`TELEGRAM_API_ID` and `TELEGRAM_API_HASH`). Unlike Telegram bot tokens, user accounts can initiate 1-on-1 private direct messages (DMs) to any user without prior interactions.
2. **Session Storage**: Sessions are persisted as SQLite `.session` files inside `store/telegram/` (e.g. `telegram_session.session`). On startup, the client reuses stored crypto keys without needing re-authentication.
3. **Multi-Account Support**: Tools accept an `account` parameter (`default`, `account_1`, `account_2`), allowing dynamic switching between multiple personal and secondary accounts.
4. **Entity Resolution**: Automatically converts `@username`, international phone numbers (`+91...`), user IDs (`12345678`), supergroup IDs (`-100xxxxxxxxxx`), and channel invite links into Telegram input entities.
5. **Forum / Topics Support**: Community supergroup forum topics are fully supported via `topic_id`.

### Available Telegram Tools (14 Consolidated Super-Tools)

#### 📨 Messaging & Actions
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_send_message` | `target`, `text`, `file_path`, `reply_to_msg_id`, `topic_id`, `typing_delay`, `account` | Send message or file (photo, video, audio, PDF) with text as caption, replies, and forum topic routing. |
| `telegram_message_action` | `chat_id`, `action`, `message_id`, `message_ids`, `text`, `reaction`, `to_chat`, `notify`, `unpin_all`, `max_id`, `revoke`, `account` | Multi-action tool: `'edit'` text, `'delete'` messages, `'react'` with emoji, `'pin'`/`'unpin'`, `'forward'`, `'mark_read'`. |
| `telegram_set_typing` | `chat_id`, `action`, `account` | Broadcast live typing or media presence indicator (`'typing'`, `'photo'`, `'document'`, `'audio'`). |
| `telegram_transcribe_voice` | `chat_id`, `message_id`, `account` | Transcribe voice notes/videos to text via Groq Whisper pool (round-robin multi-key, RPM tracker, local audio fallback). |

#### 🔍 Dialogs, History & Media
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_list_dialogs` | `limit`, `filter_type`, `search_query`, `account` | List recent conversations (all, groups, channels, users, forums) with unread counts. |
| `telegram_get_history` | `chat_id`, `limit`, `offset_id`, `account` | Fetch historical messages from any chat with backward pagination and media metadata. |
| `telegram_search_messages`| `query`, `chat_id`, `limit`, `account` | Search for keyword within a chat or globally across dialogs. |
| `telegram_download_media` | `chat_id`, `message_id`, `output_dir`, `account` | Download media (photo, voice note, video, PDF) to local disk. |

#### 👥 Groups, Channels & Forums
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_manage_chat` | `action`, `chat_id`, `title`, `topic`, `about`, `photo_path`, `is_channel`, `user_id`, `users`, `account` | Unified chat management: `'get_info'`, `'create'` group/channel, `'update'` title/topic/avatar, `'get_invite_link'`, `'join'`, `'leave'`, `'add_users'`, `'kick'`, `'ban'`, `'unban'`, `'promote'`, `'demote'`, `'ban_spammer'`. |
| `telegram_forum_topic` | `chat_id`, `action`, `title`, `topic_id`, `closed`, `query`, `limit`, `icon_color`, `icon_emoji_id`, `account` | Manage forum topics: `'list'` threads, `'create'` new topic, `'edit'`/close/reopen topic thread. |
| `telegram_create_poll` | `chat_id`, `question`, `options`, `is_quiz`, `correct_option_id`, `explanation`, `multiple_choice`, `topic_id`, `account` | Create native interactive Telegram polls and quizzes. |

#### 👤 Profile, Bot & Moderation
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_user_settings` | `user_id`, `action`, `query`, `mute_minutes`, `mute_forever`, `account` | Profile & privacy: `'get_profile'`, `'get_me'`, `'search_contacts'`, `'block'`, `'unblock'`, `'mute'`, `'unmute'`. |
| `telegram_bot_post` | `chat_id`, `text`, `buttons`, `document_path`, `photo_url`, `pin` | Broadcast official announcements/PDFs/photos with inline URL/callback buttons and optional pin. |
| `telegram_get_status` | `account` | Live health for user accounts, official Bot API, and Groq Whisper pool. |


---

## 💬 WhatsApp MCP Connection (Go whatsmeow Bridge)

### How It Operates Under the Hood
1. **Go Multi-Device Bridge (`whatsapp-bridge/`)**:
   - Built on Go [whatsmeow](https://github.com/tulir/whatsmeow), connecting directly to WhatsApp Multi-Device WebSocket servers.
   - Headless, ultra-fast, and memory-efficient (~30–50 MB RAM vs 800+ MB for Puppeteer).
   - Listens on `http://localhost:8080` and exposes a comprehensive JSON REST API.
2. **Interactive Pairing**:
   - Access `http://localhost:8080` in your browser to view a live, self-refreshing QR code.
   - Scan with WhatsApp (**Linked Devices → Link a Device**). Credentials persist automatically in `store/whatsapp.db`.
3. **Python FastMCP Layer (`whatsapp-mcp-server/`)**:
   - Functions in `whatsapp.py` make async HTTP calls to the Go bridge endpoints (`/api/send`, `/api/chats`, `/api/messages`, etc.).
   - Includes automatic retry, response normalization, and timeout handling.
4. **Target JID Normalization**:
   - Automatically formats bare phone numbers into international JIDs (`1234567890@s.whatsapp.net`).
   - Group chats use `@g.us` (`120363000000000000@g.us`).
   - Channels / Newsletters use `@newsletter`.
5. **Real-time Event Webhooks**:
   - The Go bridge dispatches instant HTTP webhooks for inbound messages (`incoming_message`), participant joins (`group_participant_join`), and leaves (`group_participant_leave`).

### Available WhatsApp Tools (11 Consolidated Super-Tools)

#### 📨 Messaging & Actions
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_send_message` | `recipient`, `message`, `media_path`, `is_voice_note`, `typing_delay`, `delay_seconds` | Unified messaging: send text, media files with captions, native voice notes (waveform), or bulk recipient lists. |
| `whatsapp_message_action` | `chat_jid`, `action`, `message_id`, `emoji`, `sender_jid` | Multi-action tool: `'delete'` message for everyone, `'react'` with emoji, `'mark_read'` (blue ticks). |
| `whatsapp_set_presence` | `chat_jid`, `is_typing`, `is_recording` | Broadcast live presence status (`'typing'`, `'recording'`, or `'paused'`). |
| `whatsapp_transcribe_voice` | `message_id`, `chat_jid` | Transcribe voice notes to text via Groq Whisper pool (round-robin multi-key, RPM tracker, local audio fallback). |
| `whatsapp_download_media` | `message_id`, `chat_jid` | Download media attachment from a message to local disk. |

#### 🔍 Chats, History & Contacts
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_list_chats` | `query`, `limit`, `page`, `include_last_message`, `sort_by` | List recent conversations (groups and DMs) sorted by activity. |
| `whatsapp_list_messages` | `chat_jid`, `query`, `limit`, `page`, `before`, `after`, `include_context` | Retrieve and search messages matching criteria with deep pagination and time filters. |
| `whatsapp_manage_contact` | `target`, `action`, `include_last_message` | Inspect contact: `'get_info'` (chat & last interaction metadata), `'search'` (by name/phone), `'block'`, `'unblock'`. |

#### 👥 Groups, Channels & Status
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_manage_group` | `action`, `group_jid`, `name`, `topic`, `photo_path`, `participants`, `is_community`, `spammer_jid`, `message_id`, `community_jid` | Unified group/community management: `'create'`, `'get_info'`, `'get_invite_link'`, `'update_info'`, `'add_members'`, `'remove_members'`, `'promote_admins'`, `'demote_admins'`, `'extract_contacts'`, `'ban_spammer'`, `'link_to_community'`. |
| `whatsapp_channels_and_status` | `action`, `message`, `media_path` | Manage Newsletters (`'list_channels'`) or post announcement/photo to Status stories (`'post_status'`). |
| `whatsapp_get_status` | `webhook_url` | Inspect bridge connection state, configure/view webhook URL, and Groq Whisper pool stats. |

---

## 🛠️ Configuring AI Clients

### 1. Claude Desktop / Cursor / Antigravity IDE (Local stdio)
Add to your `claude_desktop_config.json` or Antigravity IDE settings:

```json
{
  "mcpServers": {
    "unified-messenger": {
      "command": "python",
      "args": [
        "B:\whatsapp-server\unified_mcp.py"
      ],
      "env": {
        "PYTHONPATH": "B:\whatsapp-server",
        "TELEGRAM_API_ID": "your_api_id_here",
        "TELEGRAM_API_HASH": "your_api_hash_here",
        "WHATSAPP_API_BASE_URL": "http://localhost:8080/api"
      }
    }
  }
}
```

### 2. Telegram-Only or WhatsApp-Only Agents
For focused agents that only require one platform:

```json
{
  "mcpServers": {
    "telegram-agent": {
      "command": "python",
      "args": ["B:\whatsapp-server\telegram-mcp-server\main.py"],
      "env": {
        "TELEGRAM_API_ID": "your_api_id",
        "TELEGRAM_API_HASH": "your_api_hash"
      }
    },
    "whatsapp-agent": {
      "command": "python",
      "args": ["B:\whatsapp-server\whatsapp-mcp-server\main.py"],
      "env": {
        "WHATSAPP_API_BASE_URL": "http://localhost:8080/api"
      }
    }
  }
}
```

---

## 🐳 Running with Docker

```bash
# Build and start both Go bridge and Python environment:
docker compose up -d --build

# Inspect running logs:
docker compose logs -f
```

The Go bridge will be accessible on `http://localhost:8080`. All session databases (`whatsapp.db` and `telegram/*.session`) are preserved across container restarts inside `./store`.

---

## 🚀 CI/CD Automated Deployment

Every push to `main` executes `.github/workflows/deploy.yml`:
1. **Compilation Check**: Validates Go 1.24 compilation with SQLite3 headers on Ubuntu runners.
2. **Syntax Validation**: Verifies Python syntax across `whatsapp-mcp-server`, `telegram-mcp-server`, and `unified_mcp.py`.
3. **Automated VM Sync**: SSHs into your remote server (Azure VM) and updates the service containers seamlessly.

---

## 🛡️ Responsible Usage

- **Telegram**: Only monitor and participate in groups where you are an authorized member. Follow Telegram terms of service and avoid aggressive API calling.
- **WhatsApp**: Uses the WhatsApp Web Multi-Device protocol. Avoid bulk cold messaging to prevent account flagging.

---

## 📄 License
MIT
