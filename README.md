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

### Available Telegram Tools (8 Consolidated Super-Tools)

| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_send_message` | `target`, `text`, `file_path`, `reply_to_msg_id`, `topic_id`, `typing_delay`, `buttons`, `account` | Send message or file (photo, video, audio, PDF) with text as caption, replies, bot interactive buttons, and forum topic routing. |
| `telegram_message_action` | `chat_id`, `action`, `message_id`, `message_ids`, `text`, `reaction`, `to_chat`, `notify`, `unpin_all`, `max_id`, `revoke`, `output_dir`, `account` | Action on messages: `'edit'`, `'delete'`, `'react'` with emoji, `'pin'`, `'unpin'`, `'forward'`, `'mark_read'`, or `'download'` media attachment. |
| `telegram_transcribe_voice` | `chat_id`, `message_id`, `account` | Transcribe voice notes/videos to text via Groq Whisper pool (round-robin multi-key, RPM tracker, local audio fallback). Works on free non-premium accounts. |
| `telegram_list_dialogs` | `limit`, `filter_type`, `search_query`, `account` | List recent conversations (all, groups, channels, users, forums) with unread counts. |
| `telegram_get_history` | `chat_id`, `query`, `limit`, `offset_id`, `account` | Fetch or search historical messages from any chat with backward pagination and media metadata. |
| `telegram_manage_chat` | `action`, `chat_id`, `title`, `topic`, `about`, `photo_path`, `is_channel`, `user_id`, `users`, `topic_id`, `poll_question`, `poll_options`, `account` | Unified chat management: `'get_info'`, `'create'` group/channel, `'update'` title/topic/avatar, `'get_invite_link'`, `'join'`, `'leave'`, `'add_users'`, `'kick'`, `'ban'`, `'promote'`, `'ban_spammer'`, forum topics (`'create_topic'`, `'edit_topic'`, `'list_topics'`), and interactive polls (`'create_poll'`). |
| `telegram_user_settings` | `user_id`, `action`, `query`, `mute_minutes`, `mute_forever`, `account` | User profile & privacy: `'get_profile'`, `'get_me'`, `'search_contacts'`, `'block'`, `'unblock'`, `'mute'`, `'unmute'`. |
| `telegram_get_status` | `account` | Live health for user accounts, official Bot API, and Groq Whisper pool. |


---

## 💬 WhatsApp MCP Connection (Go whatsmeow Bridge)

### How It Operates Under the Hood
1. **Go Multi-Device Bridge (`whatsapp-bridge/`)**:
   - Built on Go [whatsmeow](https://github.com/tulir/whatsmeow), connecting directly to WhatsApp Multi-Device WebSocket servers.
   - Headless, ultra-fast, and memory-efficient (~30–50 MB RAM vs 800+ MB for Puppeteer).
   - Listens on `http://localhost:8080` and exposes a comprehensive JSON REST API.
2. **Interactive Pairing & Re-login Web UI**:
   - Access `http://localhost:8080` (`GET /`) in your browser to view live WhatsApp connection status (`connected` / `logged_in` vs `logged_out`) and, when logged out, a self-refreshing QR code (`GET /qr`, `/api/auth/qr`, `/api/auth/qr.png`, `POST /api/auth/relogin`).
   - If WhatsApp logs out the session (`events.LoggedOut`), the bridge automatically initiates a fresh QR pairing session so you can re-scan without restarting.
   - Scan with WhatsApp (**Linked Devices → Link a Device**). Credentials persist automatically in `store/whatsapp.db`.
   - For local desktop setup (bridge URL, QR iframe, and Groq keys), you can also run `python whatsapp/server/login_ui.py` (`http://localhost:8766`).
3. **Python FastMCP Layer (`whatsapp-mcp-server/`)**:
   - Functions in `whatsapp.py` make async HTTP calls to the Go bridge endpoints (`/api/send`, `/api/chats`, `/api/messages`, etc.).
   - Includes automatic retry, response normalization, and timeout handling.
4. **Target JID Normalization**:
   - Automatically formats bare phone numbers into international JIDs (`1234567890@s.whatsapp.net`).
   - Group chats use `@g.us` (`120363000000000000@g.us`).
   - Channels / Newsletters use `@newsletter`.
5. **Real-time Event Webhooks**:
   - The Go bridge dispatches instant HTTP webhooks for inbound messages (`incoming_message`), participant joins (`group_participant_join`), and leaves (`group_participant_leave`).

### Available WhatsApp Tools

| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_send_message` | `recipient`, `message`, `media_path`, `is_voice_note`, `typing_delay`, `delay_seconds` | Unified messaging: send text, local media files with captions, native voice notes, status stories (`recipient='status'`), or bulk recipient lists. |
| `whatsapp_forward_message` | `source_chat_jid`, `message_id`, `target_jid` | Manually forward a stored message (text or media) from any chat (e.g., channel `@newsletter`, group, or DM) to any target with WhatsApp's "Forwarded" label. |
| `whatsapp_message_action` | `chat_jid`, `action`, `message_id`, `emoji`, `sender_jid` | Action on messages: `'delete'` message for everyone, `'react'` with emoji, `'mark_read'` (blue ticks), or `'download'` media attachment. |
| `whatsapp_transcribe_voice` | `message_id`, `chat_jid` | Transcribe voice notes to text via Groq Whisper pool (round-robin multi-key, RPM tracker, local audio fallback). |
| `whatsapp_list_chats` | `query`, `limit`, `page`, `include_last_message`, `sort_by` | List recent conversations (groups and DMs) sorted by activity. |
| `whatsapp_list_messages` | `chat_jid`, `query`, `limit`, `page`, `before`, `after`, `include_context` | Retrieve and search messages matching criteria with deep pagination and time filters. |
| `whatsapp_manage_contact` | `target`, `action`, `include_last_message`, `is_typing`, `is_recording` | Contact management: `'get_info'` (chat & last interaction metadata), `'search'` (by name/phone), `'block'`, `'unblock'`, or `'set_presence'` (typing/recording). |
| `whatsapp_manage_group` | `action`, `group_jid`, `name`, `topic`, `photo_path`, `participants`, `is_community`, `spammer_jid`, `message_id`, `community_jid` | Unified group/community/channel management: `'create'`, `'get_info'`, `'get_invite_link'`, `'update_info'`, `'add_members'`, `'remove_members'`, `'promote_admins'`, `'demote_admins'`, `'extract_contacts'`, `'ban_spammer'`, `'link_to_community'`, `'list_channels'`. |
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
