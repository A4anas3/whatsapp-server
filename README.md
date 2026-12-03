# Unified Messaging Hub — WhatsApp & Telegram MCP Server

[![CI/CD Deployment](https://github.com/A4anas3/whatsapp-server/actions/workflows/deploy.yml/badge.svg)](https://github.com/A4anas3/whatsapp-server/actions/workflows/deploy.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Go 1.26](https://img.shields.io/badge/Go-1.26-00ADD8.svg)](https://go.dev/)
[![MCP](https://img.shields.io/badge/MCP-FastMCP-green.svg)](https://modelcontextprotocol.io/)

Give any AI agent a WhatsApp and Telegram account. **82 MCP tools** — send messages and media, manage groups and channels, moderate spam, forward messages, read history — from Claude, Codex, ChatGPT, Hermes agents, Muse, or your own agent.

One server, two networks, zero copy-paste. Your agents talk to real chats; every incoming message is auto-saved to a local SQLite store so nothing is ever lost.

---

## What it is

| Piece | What it does |
| --- | --- |
| **Go WhatsApp bridge** (`whatsapp/bridge/`) | A whatsmeow multi-device bridge. REST API on `:8080`, QR login UI, message store. |
| **WhatsApp MCP server** (`whatsapp/server/`) | 31 FastMCP tools over the bridge: messages, media, groups, channels, communities, moderation. |
| **Telegram MCP server** (`telegram-mcp-server/`) | 51 FastMCP tools over Telethon (MTProto user client): DMs, groups, topics, polls, bots. |
| **Unified MCP server** (`unified_mcp.py`) | One entrypoint that exposes both suites together. This is what your agent connects to. |

```
                          ┌──────────────────────────────────────────────┐
                          │                  AI AGENTS                   │
                          │  Claude • Codex • ChatGPT • Hermes • Muse   │
                          └──────────────────────┬───────────────────────┘
                                                 │ MCP (stdio / HTTP)
                                  ┌───────────────▼───────────────────────┐
                                  │          unified_mcp.py (FastMCP)     │
                                  │   whatsapp_* tools • telegram_* tools │
                                  └───────┬───────────────────┬───────────┘
                                          │                   │
                          HTTP (localhost:8080)     MTProto (Telethon)
                                          │                   │
                    ┌─────────────────────▼─────┐   ┌────────▼──────────────┐
                    │   Go whatsmeow bridge     │   │  Telegram servers     │
                    │   QR login • REST • store │   │  DMs • groups • bots  │
                    └───────────────────────────┘   └───────────────────────┘
```

---

## Features

- **Send anything** — text, photos, PDFs, documents, voice notes, polls, reactions, statuses.
- **Manual forward** — forward any stored message (text or media) to any chat, group, or channel, with WhatsApp's "Forwarded" label. You decide each forward; nothing forwards by itself. (`whatsapp_forward_message` / `POST /api/message/forward`)
- **Login UI that heals itself** — open `http://localhost:8080` for a live QR code and connection status. If WhatsApp logs out, the bridge starts a fresh QR pairing automatically — no restart, no redeploy.
- **Every message auto-saved** — incoming messages (and history sync) land in a local SQLite store (`store/messages.db`). Old messages stay searchable and forwardable after re-login.
- **Groups, channels & communities** — create groups, manage participants, invite links, topics, photos, link/unlink communities, list subgroups, extract contacts.
- **Moderation** — ban and clean spammers, block contacts, delete messages, mute chats.
- **Telegram forums** — topics, polls, pin/unpin, edit, react, typing indicators, bot posts.
- **Media** — download media from either network, upload files, transcribe voice notes, extract PDF text.
- **Webhooks** — the bridge dispatches real-time events (`incoming_message`, `group_participant_join`, `group_participant_leave`).

---

## Quickstart (Docker — recommended)

```bash
git clone https://github.com/A4anas3/whatsapp-server.git
cd whatsapp-server
docker compose up -d --build
```

Then open **http://localhost:8080** and scan the QR code with WhatsApp (Linked Devices). The bridge stays logged in across restarts; the session lives in `./store` (gitignored, never committed).

For Telegram, copy the example env and fill in your own API credentials from https://my.telegram.org/apps:

```bash
cp telegram-mcp-server/.env.example telegram-mcp-server/.env
# edit .env: TELEGRAM_API_ID, TELEGRAM_API_HASH
```

---

## Manual setup (no Docker)

**1. WhatsApp bridge (Go 1.26+)**

```bash
cd whatsapp/bridge
go build -o whatsapp-bridge main.go
PORT=8080 ./whatsapp-bridge
```

**2. Python MCP servers (Python 3.11+)**

```bash
# WhatsApp tools (uses uv; see whatsapp/server/pyproject.toml)
cd whatsapp/server
uv sync
# Telegram tools
cd ../../telegram-mcp-server
pip install -r requirements.txt
```

**3. Run the unified server**

```bash
python unified_mcp.py
```

It speaks MCP over stdio — this is the command every agent below points at.

---

## Connect your agent

All setups below point at the same server: `python unified_mcp.py` (use the absolute path on your machine). The bridge must be running on `http://localhost:8080` for the WhatsApp tools; the Telegram tools need your `.env` credentials.

| Agent | Transport | How |
| --- | --- | --- |
| Claude Desktop / Claude Code | stdio | `claude_desktop_config.json` or `claude mcp add` |
| Codex | stdio | `~/.codex/config.toml` |
| ChatGPT | HTTP (remote MCP) | Expose the server over HTTP, add its URL in Settings → Connectors |
| Hermes agents / any MCP agent | stdio | Point the framework's MCP client at `unified_mcp.py` |
| Muse | stdio | Add as a custom MCP server |
| Custom agent | stdio or REST | MCP SDK, or call the bridge REST API directly |

### Claude (Desktop and Claude Code)

Claude Desktop — add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "whatsapp-telegram": {
      "command": "python",
      "args": ["/absolute/path/to/whatsapp-server/unified_mcp.py"]
    }
  }
}
```

Claude Code — one command:

```bash
claude mcp add whatsapp-telegram -- python /absolute/path/to/whatsapp-server/unified_mcp.py
```

Restart Claude and the tools appear as `whatsapp_*` and `telegram_*`.

### Codex

Add to `~/.codex/config.toml`:

```toml
[mcp_servers.whatsapp-telegram]
command = "python"
args = ["/absolute/path/to/whatsapp-server/unified_mcp.py"]
```

Restart Codex. The tools are available in every session.

### ChatGPT (remote MCP over the internet)

ChatGPT connects to **remote** MCP servers over HTTP — it cannot run a local stdio server directly. So expose this server over HTTP first, then add it in ChatGPT:

1. Put a stdio-to-HTTP MCP bridge in front of the server (for example [mcp-proxy](https://github.com/Sparfenyuk/mcp-proxy)) and note the URL it serves, e.g. `http://localhost:8081/sse`.
2. In ChatGPT, go to **Settings → Connectors** (Plus/Pro) → add an MCP server → paste that URL.
3. ChatGPT can now call the WhatsApp and Telegram tools from any chat.

Notes:
- The bridge must be reachable from wherever ChatGPT connects — run the HTTP bridge on a server with a public URL (a VPS, a tunnel, or your own host) and protect it: ChatGPT's connector supports authenticated MCP servers, so put auth in front before exposing it to the internet.
- If you only need ChatGPT to *act* on WhatsApp/Telegram (rather than browse tools), the bridge REST API on `:8080` works as a Custom GPT Action instead — same endpoints, plain HTTP.

### Hermes agents (and any MCP-compatible agent)

If your agent framework speaks MCP, no special setup is needed — point its MCP client at the unified server over stdio. Example with the MCP Python SDK:

```python
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

server_params = StdioServerParameters(
    command="python",
    args=["/absolute/path/to/whatsapp-server/unified_mcp.py"],
)

async with stdio_client(server_params) as (read, write):
    async with ClientSession(read, write) as session:
        await session.initialize()
        tools = await session.list_tools()  # 82 tools, whatsapp_* + telegram_*
```

The same works from the TypeScript SDK (`@modelcontextprotocol/sdk`) and from frameworks such as LangChain, AutoGen, and Hermes-based agent runtimes.

### Muse

Add this repo as a custom MCP server in Muse: stdio transport, command `python`, args `["/absolute/path/to/whatsapp-server/unified_mcp.py"]`. Muse then gets the full WhatsApp + Telegram toolset in its own sessions.

### Custom agent (REST API, no MCP needed)

Don't want MCP at all? Talk to the Go bridge directly — plain HTTP on `:8080`:

```bash
# Send a message
curl -X POST http://localhost:8080/api/send \
  -H 'Content-Type: application/json' \
  -d '{"recipient": "919876543210", "message": "Hello from the bridge"}'

# Forward a stored message (manual — you choose source and target)
curl -X POST http://localhost:8080/api/message/forward \
  -H 'Content-Type: application/json' \
  -d '{"source_chat_jid": "120363000000000000@newsletter",
       "message_id": "A5DA5FE03C13F22643E73C7D55479B3F",
       "target_jid": "120363000000000000@g.us"}'

# Connection status
curl http://localhost:8080/api/auth/status
```

See [Bridge REST API](#bridge-rest-api) for the full endpoint list.

---

## Tools

**WhatsApp — 31 tools** (`whatsapp_*`)

| Group | Tools |
| --- | --- |
| Messages | `send_message`, `send_file`, `download_media`, `delete_message`, `forward_message`, `react_to_message`, `mark_as_read`, `set_presence`, `post_status`, `transcribe_voice`, `list_messages`, `message_action` |
| Chats & channels | `list_chats`, `list_channels`, `search_contacts`, `get_status` |
| Groups & communities | `create_group`, `get_group_info`, `get_group_invite_link`, `update_group_participants`, `extract_group_contacts`, `set_group_name`, `set_group_topic`, `set_group_photo`, `manage_group`, `list_community_subgroups`, `link_group_to_community`, `unlink_group_from_community` |
| Moderation | `ban_and_clean_spammer`, `block_contact`, `manage_contact` |

**Telegram — 51 tools** (`telegram_*`)

| Group | Tools |
| --- | --- |
| Messages | `send_message`, `send_file`, `download_media`, `edit_message`, `delete_message`, `forward_messages`, `react_to_message`, `pin_message`, `unpin_message`, `mark_as_read`, `set_typing`, `create_poll`, `transcribe_voice`, `get_history`, `search_messages`, `cleanup_messages`, `message_action` |
| Chats & groups | `list_dialogs`, `create_group`, `create_channel`, `get_chat_info`, `get_invite_link`, `manage_participants`, `set_chat_title`, `set_chat_topic`, `set_chat_photo`, `join_channel`, `leave_chat`, `mute_chat`, `unmute_chat`, `manage_chat`, `get_me`, `get_user_profile`, `search_contacts` |
| Forums | `create_forum_topic`, `edit_forum_topic`, `get_forum_topics` |
| Bots & moderation | `bot_send_post`, `bot_send_document`, `bot_pin_message`, `interact_with_bot`, `ban_and_clean_spammer`, `block_user`, `unblock_user`, `user_settings`, `get_status` |
| Files | `get_media_bundle`, `get_media_file`, `extract_pdf_text`, `upload_media_file`, `send_server_file` |

Every tool carries a full description — what it does, when to use it, its arguments, and what it returns — so agents use the right one without guessing.

---

## WhatsApp login UI

The bridge serves its own login page — no separate app needed:

| Route | What it shows |
| --- | --- |
| `GET /` | Login & connection-status page (QR code when logged out) |
| `GET /qr` | Compact QR pairing view |
| `GET /api/auth/status` | JSON: `connected`, `logged_in`, `phone`, `push_name`, `qr_available`, `state` |
| `GET /api/auth/qr` | JSON with the live QR code + base64 data URL |
| `GET /api/auth/qr.png` | The QR code as a PNG |
| `POST /api/auth/relogin` | Start a fresh QR pairing |

A standalone Python login UI is also included (`whatsapp/server/login_ui.py`) — it polls the status every few seconds and offers a **New QR** button backed by `POST /action/relogin`.

If WhatsApp logs the session out, the bridge starts a fresh QR pairing on its own — scan the new code and you're back, no restart.

---

## Message store

Every incoming WhatsApp message is saved automatically to `store/messages.db` (SQLite) the moment it arrives — text, sender, chat, timestamp, and media metadata (type, filename, hashes, size). History sync saves older messages the same way. A message is skipped only if it has no text *and* no media.

That means:
- Old messages survive logout, restarts, and container rebuilds (the store is a bind-mounted volume, `./store`).
- Old messages can be read, searched, and forwarded exactly like new ones.
- The Python tools read the same store, so agents see the full history.

Telegram sessions live in `store/telegram/` as Telethon `.session` files. `store/` is gitignored — sessions and message history never enter git.

---

## Bridge REST API

Base URL: `http://localhost:8080` (or `$PORT`).

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Login UI (QR + status) |
| `/qr` | GET | QR pairing view |
| `/api/auth/status` | GET | Connection status |
| `/api/auth/qr` | GET | QR code (JSON) |
| `/api/auth/qr.png` | GET | QR code (PNG) |
| `/api/auth/relogin` | POST | Start fresh QR pairing |
| `/api/send` | POST | Send text/media message |
| `/api/react` | POST | React to a message |
| `/api/chats` | GET | List chats |
| `/api/messages` | GET | List stored messages |
| `/api/channels` | GET | List channels |
| `/api/download` | GET | Download media |
| `/api/presence` | POST | Set presence / typing |
| `/api/mark-read` | POST | Mark messages read |
| `/api/message/delete` | POST | Delete a message |
| `/api/message/forward` | POST | Forward a stored message |
| `/api/group/info` | GET | Group info |
| `/api/group/create` | POST | Create group |
| `/api/group/invite-link` | GET | Group invite link |
| `/api/group/participants` | GET/POST | Group participants |
| `/api/group/photo` | POST | Set group photo |
| `/api/group/topic` | POST | Set group topic |
| `/api/group/name` | POST | Set group name |
| `/api/user/block` | POST | Block a user |
| `/api/community/link` | POST | Link group to community |
| `/api/community/unlink` | POST | Unlink group from community |
| `/api/community/subgroups` | GET | List community subgroups |
| `/api/webhook/config` | GET/POST | Real-time event webhooks |

---

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8080` | Bridge HTTP port |
| `QR_MODE` | `http` | QR delivery mode for the bridge |
| `WHATSAPP_BRIDGE_URL` / `WHATSAPP_API_BASE_URL` | `http://localhost:8080` | Bridge URL for the Python tools |
| `TELEGRAM_API_ID` | — | Telegram API id from https://my.telegram.org/apps |
| `TELEGRAM_API_HASH` | — | Telegram API hash from https://my.telegram.org/apps |
| `TELEGRAM_SESSION_DIR` | `store/telegram` | Where Telethon sessions live |
| `TELEGRAM_SESSION_NAME` | `telegram_session` | Primary session name |
| `TELEGRAM_SESSION_STRING` | — | Optional string session (no session file) |
| `TELEGRAM_MESSAGE_RETENTION_DAYS` | — | How long Telegram history is kept |
| `TELEGRAM_BOT_TOKEN` | — | Optional bot token |
| `LOGIN_UI_PORT` | `8766` | Port for the standalone login UI |
| `GROQ_API_KEY` | — | Optional, for voice transcription |

Put Telegram credentials in `telegram-mcp-server/.env` (copy `.env.example`). Never commit `.env` or anything under `store/`.

---

## Deployment

`docker-compose.yml` runs the bridge as `whatsapp-server` on `:8080` with `./store` persisted. GitHub Actions (`.github/workflows/deploy.yml`) builds the image and deploys it to a server over SSH — set `SERVER_HOST` and `SERVER_SSH_KEY` in the repo secrets.

```bash
docker compose up -d --build   # build + start
docker compose logs -f          # watch the bridge
docker compose down             # stop (store/ is kept)
```

---

## Security & privacy

- **Your sessions stay yours.** WhatsApp and Telegram sessions live only in `./store` on your machine. Nothing in this repo phones home, and no credentials are in git — `.env`, `store/`, `*.db`, and `*.session` are all gitignored.
- **Secrets go in environment variables**, never in code or commits.
- **Forwarding is manual.** No message is ever forwarded automatically — every forward is an explicit tool call with a source and a target you choose.
- **The bridge listens on localhost by default.** If you expose `:8080` or the MCP HTTP bridge to the internet (for ChatGPT or remote agents), put authentication in front of it first.

---

## Contributing

Issues and pull requests are welcome. Please keep changes additive — this repo is used in production, so don't break existing endpoints or tools. Run `gofmt` on Go changes and `py_compile` on Python changes before opening a PR.

## License

MIT — see [LICENSE](LICENSE).
