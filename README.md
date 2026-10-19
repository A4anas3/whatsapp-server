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

### Available Telegram Tools (41 Tools)

#### 📨 Messaging & Dialogs
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_send_message` | `target`, `text`, `reply_to_msg_id`, `topic_id`, `typing_delay`, `account` | Send message to any @username, phone number, chat ID, or forum topic with typing simulation. |
| `telegram_edit_message` | `chat_id`, `message_id`, `text`, `account` | Edit the text of an existing message sent by this account in a chat. |
| `telegram_send_file` | `chat_id`, `file_path`, `caption`, `topic_id`, `account` | Send photo, video, audio, or document to any chat. |
| `telegram_react_to_message` | `chat_id`, `message_id`, `reaction`, `account` | Add emoji reaction (e.g. `👍`, `🔥`, `❤️`) to any message. |
| `telegram_set_typing` | `chat_id`, `action`, `account` | Broadcast typing, uploading photo/document, or recording audio status. |
| `telegram_mark_read` | `chat_id`, `max_id`, `account` | Mark chat messages as read up to a specific message ID. |
| `telegram_list_dialogs` | `limit`, `account`, `filter_type`, `search_query` | List recent conversations (DMs, groups, channels, forums) with unread counts. |
| `telegram_get_history` | `chat_id`, `limit`, `offset_id`, `account` | Fetch historical messages from any chat with backward pagination. |
| `telegram_search_messages`| `query`, `chat_id`, `limit`, `account` | Search for keyword within a chat or globally across dialogs. |
| `telegram_forward_messages`| `from_chat`, `message_ids`, `to_chat`, `account` | Forward one or multiple messages between chats. |
| `telegram_delete_messages` | `chat_id`, `message_ids`, `revoke`, `account` | Delete messages (for yourself or revoked for everyone). |
| `telegram_download_media` | `chat_id`, `message_id`, `output_dir`, `account` | Download media (photo, voice note, video, PDF) to local disk. |
| `telegram_transcribe_voice` | `chat_id`, `message_id`, `account` | Transcribe voice note or video message to text using Telegram native speech-to-text or Whisper. |
| `telegram_create_poll` | `chat_id`, `question`, `options`, `is_quiz`, `correct_option_id` | Create native Telegram polls and interactive quizzes. |
| `telegram_pin_message` | `chat_id`, `message_id`, `notify`, `account` | Pin a message in a group or channel with optional sound alert. |
| `telegram_unpin_message` | `chat_id`, `message_id`, `unpin_all`, `account` | Unpin a specific message or unpin all messages in a chat. |

#### 🏷️ Supergroup Forum Topics
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_create_forum_topic` | `chat_id`, `title`, `icon_color`, `icon_emoji_id`, `account` | Create a new discussion forum topic thread in a supergroup. |
| `telegram_edit_forum_topic` | `chat_id`, `topic_id`, `title`, `icon_emoji_id`, `closed`, `account` | Edit, rename, or close/reopen a forum topic thread in a supergroup. |
| `telegram_get_forum_topics` | `chat_id`, `query`, `limit`, `account` | List forum topic threads in a supergroup with title search and pagination. |

#### 👥 Groups & Channels Management
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_get_chat_info` | `chat_id`, `account` | Inspect group/user metadata, permissions, and participant counts. |
| `telegram_create_group` | `title`, `users`, `account` | Create new groups or supergroups and invite initial members. |
| `telegram_create_channel` | `title`, `about`, `megagroup`, `account` | Create a new public/private broadcast channel or supergroup. |
| `telegram_join_channel` | `channel_identifier`, `account` | Join a public or private group/channel by @username or invite link. |
| `telegram_leave_chat` | `chat_id`, `account` | Leave a Telegram group, supergroup, or channel. |
| `telegram_add_participants`| `chat_id`, `users`, `account` | Add contacts or users to an existing group. |
| `telegram_manage_participants` | `chat_id`, `user_id`, `action`, `account` | Kick, ban, unban, restrict, promote to admin, or demote a participant. |
| `telegram_ban_and_clean_spammer` | `chat_id`, `user_id`, `delete_all_messages`, `account` | Instantly ban spammer and wipe all their recent messages from the group. |
| `telegram_get_invite_link` | `chat_id`, `account` | Retrieve or export the public invite link (`t.me/...`). |
| `telegram_set_chat_title` | `chat_id`, `title`, `account` | Update the title of any managed group or channel. |
| `telegram_set_chat_topic` | `chat_id`, `topic_or_about`, `account` | Update the description / about text of a group or channel. |
| `telegram_set_chat_photo` | `chat_id`, `photo_path`, `account` | Update the profile avatar picture of a group or channel. |

#### 👤 Contacts, Identity & Moderation
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_search_contacts` | `query`, `limit`, `account` | Global search for Telegram users by name or username. |
| `telegram_get_me` | `account` | Inspect the profile details of the logged-in user account. |
| `telegram_get_user_profile` | `user_id`, `account` | Retrieve full profile with bio/about, mutual groups, and username. |
| `telegram_block_user` | `user_id`, `account` | Block a user on Telegram to prevent incoming direct messages and calls. |
| `telegram_unblock_user` | `user_id`, `account` | Unblock a previously blocked user on Telegram. |
| `telegram_mute_chat` | `chat_id`, `mute_minutes`, `mute_forever`, `account` | Mute notification alerts from a Telegram group, channel, or direct chat. |
| `telegram_unmute_chat` | `chat_id`, `account` | Unmute notification alerts from a previously muted chat. |
| `telegram_get_transcriber_pool_status` | None | Inspect active Groq API keys, current RPM requests, and rate limit cooldown health. |

#### 🤖 Official Bot Managed Posts & Broadcasts
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `telegram_bot_send_post` | `chat_id`, `text`, `parse_mode`, `buttons`, `photo_url`, `disable_web_page_preview` | Broadcast official announcements/posts via Bot API with inline URL/callback buttons. |
| `telegram_bot_send_document` | `chat_id`, `document_path_or_url`, `filename`, `caption`, `topic_id` | Broadcast official PDFs, reports, or documents via Bot API. |
| `telegram_bot_pin_message` | `chat_id`, `message_id`, `notify` | Pin official broadcast announcement in a group or channel via Bot. |
| `telegram_get_accounts_status`| `account` | Check live connection and authorization health for user accounts & Bot. |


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

### Available WhatsApp Tools (32 Tools)

#### 📨 Messaging & Presence
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_send_message` | `recipient`, `message`, `typing_delay` | Send message to a phone number, group JID, or contact with human typing simulation. |
| `whatsapp_send_file` | `recipient`, `media_path` | Send pictures, documents, or videos to any chat or group. |
| `whatsapp_send_audio_message`| `recipient`, `media_path` | Send voice note / audio file (auto-converted to Opus .ogg). |
| `whatsapp_transcribe_voice` | `message_id`, `chat_jid` | Transcribe voice note into text using Groq Whisper multi-key round-robin pool. |
| `whatsapp_mark_as_read` | `chat_jid`, `message_id`, `sender` | Mark message as read, triggering double blue ticks for sender. |
| `whatsapp_react_to_message` | `chat_jid`, `message_id`, `emoji` | Add or remove emoji reaction on any WhatsApp message. |
| `whatsapp_set_presence` | `chat_jid`, `is_typing`, `is_recording`| Broadcast live "typing..." or "recording audio..." presence indicator. |
| `whatsapp_download_media` | `message_id`, `chat_jid` | Download media attachment from a message to local disk. |
| `whatsapp_delete_message` | `chat_jid`, `message_id`, `sender_jid` | Revoke / delete message for everyone in a chat or group. |
| `whatsapp_send_bulk_messages`| `targets`, `message`, `delay_seconds`, `media_path` | Safely dispatch bulk messages across multiple recipients with spacing. |

#### 👥 Groups & Communities Management
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_create_group` | `name`, `participants`, `is_community`| Create a new WhatsApp Group or Community with initial members. |
| `whatsapp_get_group_info` | `group_jid` | Inspect group metadata, description, and full participant roster. |
| `whatsapp_get_group_invite_link` | `group_jid`, `reset` | Retrieve or reset the official group invite link (`chat.whatsapp.com/...`). |
| `whatsapp_set_group_name` | `group_jid`, `name` | Rename or update the title/subject of a WhatsApp group. |
| `whatsapp_set_group_topic` | `group_jid`, `topic` | Update the description / topic of a WhatsApp group. |
| `whatsapp_set_group_photo` | `group_jid`, `photo_path`, `photo_base64` | Change or remove the group profile avatar picture. |
| `whatsapp_update_group_participants` | `group_jid`, `participants`, `action` | Add, remove (kick), promote to admin, or demote members. |
| `whatsapp_link_group_to_community` | `community_jid`, `group_jid` | Link a group as a child into a parent WhatsApp Community. |
| `whatsapp_extract_group_contacts` | `group_jid`, `include_admins_only`| Clean and extract all international phone numbers (+91...) and names. |
| `whatsapp_ban_and_clean_spammer` | `group_jid`, `spammer_jid`, `message_id`, `block` | 1-Click moderation: deletes spam message, kicks spammer, and blocks user. |
| `whatsapp_block_contact` | `jid`, `action` | Block or unblock any contact on WhatsApp. |
| `whatsapp_get_auth_status` | None | Check WhatsApp bridge connection and login authentication status. |
| `whatsapp_set_webhook_url` | `webhook_url` | Configure or retrieve the real-time event webhook URL for WhatsApp events. |

#### 📢 Channels (Newsletters) & Stories
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_list_channels` | None | List all WhatsApp Channels / Newsletters the account follows or owns. |
| `whatsapp_post_status` | `message`, `media_path` | Post an announcement, update, or photo to WhatsApp Status (Stories). |

#### 🔍 Chats, History & Contacts
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `whatsapp_list_chats` | `query`, `limit`, `page`, `include_last_message`, `sort_by` | List recent chats with contacts and groups. |
| `whatsapp_list_messages` | `chat_jid`, `query`, `limit`, `page`, `before`, `after` | Search and list messages with deep pagination and date filters. |
| `whatsapp_search_contacts` | `query` | Search contacts by name or phone number. |
| `whatsapp_get_chat` | `chat_jid`, `include_last_message` | Get detailed metadata for a specific chat. |
| `whatsapp_get_direct_chat_by_contact` | `sender_phone_number` | Retrieve direct chat metadata by contact phone number. |
| `whatsapp_get_contact_chats` | `jid`, `limit`, `page` | Get all group and direct chats involving a contact. |
| `whatsapp_get_last_interaction` | `jid` | Get the most recent message exchanged with a contact. |
| `whatsapp_get_message_context` | `message_id`, `before`, `after` | Retrieve messages immediately preceding and following a message. |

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
