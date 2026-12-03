# WhatsApp MCP Server (`server/`)

## What is this?

This is the **Python MCP (Model Context Protocol) server** for WhatsApp.

It is what AI agents — Claude Desktop, Cursor IDE, Antigravity IDE — actually connect to. It defines all the `whatsapp_*` tools that an AI agent can call, translates those calls into HTTP requests to the Go bridge, and returns the results back to the agent.

**This is the layer that makes WhatsApp controllable by AI.**

---

## How it fits in the system

```
        AI Agent
   (Claude / Cursor / etc.)
           │
           │  Standard MCP protocol (stdio)
           │  The agent discovers tools, calls them, gets results
           ▼
  ┌──────────────────────────┐
  │      THIS FOLDER         │
  │  main.py  ←  MCP tools   │  ← The agent talks to this
  │  whatsapp.py  ←  client  │  ← This talks to the bridge
  │  audio.py  ←  helpers    │
  └────────────┬─────────────┘
               │
               │  HTTP REST calls to localhost:8080
               ▼
        bridge/  (Go process)
        Speaks the real WhatsApp protocol
```

> The server folder contains **zero WhatsApp protocol logic**. It is purely a translation layer: MCP tool call → HTTP request → bridge → response → back to agent.

---

## Files

| File | Role |
|------|------|
| `main.py` | **MCP tool definitions** — every `@mcp.tool()` decorated function the agent can call |
| `whatsapp.py` | **HTTP client + SQLite reader** — calls the bridge REST API or reads `bridge/store/messages.db` directly |
| `audio.py` | **Audio helper** — converts audio files to OGG Opus format for WhatsApp voice notes using ffmpeg |
| `login_ui.py` | **Local Setup & Login UI** — browser UI on `:8766` for configuring bridge URL, scanning QR via bridge `/qr`, and managing Groq keys |
| `pyproject.toml` | Python project config and dependencies |

---

## MCP Tools (what AI agents can call)

Tools are grouped into logical sections:

### 📨 Core Messaging & Media
| Tool | What it does |
|------|-------------|
| `whatsapp_send_message` | Unified send: text, file, voice note, status, or bulk broadcast |
| `whatsapp_send_file` | Send a document, image, PDF, or video with caption |
| `whatsapp_download_media` | Download a photo/video/voice note to local disk |
| `whatsapp_delete_message` | Delete/revoke a message for everyone |
| `whatsapp_forward_message` | Manually forward a stored message (text or media) to another chat, group, or channel |
| `whatsapp_react_to_message` | Add or remove an emoji reaction |
| `whatsapp_mark_as_read` | Send blue ticks (mark as read) |
| `whatsapp_set_presence` | Broadcast typing or recording indicator |
| `whatsapp_post_status` | Post a WhatsApp Status story |
| `whatsapp_transcribe_voice` | Transcribe a voice note to text using Groq Whisper |

### 💬 Conversations & Chat History
| Tool | What it does |
|------|-------------|
| `whatsapp_list_chats` | List chats sorted by activity with unread counts |
| `whatsapp_list_messages` | Retrieve/search message history with filters |
| `whatsapp_list_channels` | List followed WhatsApp Channels/Newsletters |

### 🏘️ Community & Subgroup Management
| Tool | What it does |
|------|-------------|
| `whatsapp_list_community_subgroups` | List all groups linked under a community |
| `whatsapp_link_group_to_community` | Link a group into a community |
| `whatsapp_unlink_group_from_community` | Remove a group from a community |

### 👥 Group & Participant Administration
| Tool | What it does |
|------|-------------|
| `whatsapp_create_group` | Create a new group or community |
| `whatsapp_get_group_info` | Get group metadata and full member roster |
| `whatsapp_get_group_invite_link` | Get or reset the group invite link |
| `whatsapp_update_group_participants` | Add / remove / promote / demote members |
| `whatsapp_extract_group_contacts` | Export all phone numbers from a group |
| `whatsapp_ban_and_clean_spammer` | 1-click: delete spam + kick + block |
| `whatsapp_set_group_name` | Rename a group |
| `whatsapp_set_group_topic` | Update group description |
| `whatsapp_set_group_photo` | Update group profile picture |

### 🔍 Contacts & Privacy
| Tool | What it does |
|------|-------------|
| `whatsapp_search_contacts` | Search saved contacts by name or number |
| `whatsapp_block_contact` | Block or unblock a contact |

### ⚙️ System & Connection
| Tool | What it does |
|------|-------------|
| `whatsapp_get_status` | Check bridge connection health + configure webhook + Whisper pool |

### 🔁 Action Routers (backwards compatibility)
| Tool | What it does |
|------|-------------|
| `whatsapp_message_action` | Route: delete / react / mark_read / download on a message |
| `whatsapp_manage_contact` | Route: search / block / unblock / get info / set presence |
| `whatsapp_manage_group` | Route: all group/community/channel management in one call |

---

## How `whatsapp.py` works (two data sources)

The client layer has a smart fallback strategy:

```
Request comes in (e.g. list_messages)
         │
         ▼
  Does bridge/store/messages.db exist?
         │
    YES ─┤─ Read directly from SQLite (faster, richer queries)
         │
    NO  ─┤─ Call bridge REST API over HTTP (fallback)
```

- **SQLite path**: Used when the Go bridge is running on the same machine and shares the `store/` volume. Gives full SQL filtering, pagination, and context windows.
- **HTTP path**: Used when the bridge is remote (e.g. bridge on a server, MCP on your laptop) or the DB file isn't mounted locally.

---

## Running the server

**Standalone (WhatsApp only):**
```bash
cd server/
uv run main.py
# or
python main.py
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
    "whatsapp": {
      "command": "python",
      "args": ["b:/MCP-Servers/whatsapp/server/main.py"]
    }
  }
}
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `WHATSAPP_BRIDGE_URL` | `http://localhost:8080` | Base URL of the Go bridge HTTP server |
| `WHATSAPP_API_BASE_URL` | `{BRIDGE_URL}/api` | API base path (auto-derived if not set) |
| `GROQ_API_KEY` | *(required for transcription)* | Groq API key for Whisper voice-to-text |

Set these in a `.env` file at `whatsapp/` or the root `MCP-Servers/` directory.

---

## Dependencies

```toml
# pyproject.toml
mcp[cli]        # FastMCP framework
requests        # HTTP calls to the Go bridge
python-dotenv   # .env loading
pydub / ffmpeg  # Audio conversion for voice notes (via audio.py)
```
