# WhatsApp Bridge (`bridge/`)

## What is this?

This is a **Go HTTP server** — not an MCP server, not a Python service.

It is the **only component in this project that actually speaks the WhatsApp protocol**. Without it, the MCP server has no way to send or receive any WhatsApp messages.

It uses [**whatsmeow**](https://github.com/tulir/whatsmeow) — an open-source Go library that implements the WhatsApp Multi-Device WebSocket protocol — and wraps it behind a simple local REST API that the Python MCP server can call.

---

## Why does it exist as a separate component?

WhatsApp does not have an official API. The only way to automate a real WhatsApp account is to speak the WhatsApp binary protocol over WebSocket, which is complex and only has reliable implementations in Go (whatsmeow). Python has no equivalent library.

So the architecture is split:

- **Go bridge** → handles the hard part (WhatsApp protocol, authentication, encryption, media)
- **Python MCP server** → calls the Go bridge over HTTP and exposes everything as MCP tools for AI agents

The bridge is a **hard dependency** of the MCP server. They run together as one system.

---

## Architecture

```
                    AI Agent (Claude, Cursor, etc.)
                              │
                              │  MCP protocol (stdio)
                              ▼
                    Python MCP Server (server/)
                    main.py + whatsapp.py
                              │
                              │  HTTP REST  (localhost:8080)
                              ▼
              ┌─────────────────────────────┐
              │    THIS FOLDER (bridge/)    │
              │   Go HTTP server — main.go  │
              │   Built with whatsmeow      │
              └──────────────┬──────────────┘
                             │
                             │  WhatsApp Multi-Device
                             │  WebSocket + binary proto
                             ▼
                     WhatsApp Servers
              (DMs, Groups, Communities, Channels)
```

---

## What it does

| Responsibility | Details |
|---|---|
| **QR Authentication** | Scans QR code on first run to link your WhatsApp account |
| **Session persistence** | Saves the session in `store/whatsapp.db` so you don't re-scan every time |
| **Message sending** | Text, files, images, PDFs, audio, voice notes, bulk broadcast |
| **Message receiving** | Stores all incoming messages to `store/messages.db` (SQLite) |
| **Group management** | Create groups/communities, add/remove/promote members, invite links |
| **Media download** | Downloads photos, videos, documents, voice notes to local disk |
| **Presence** | Sends typing or recording indicators |
| **Webhooks** | POSTs incoming messages to a configurable webhook URL in real-time |
| **Status stories** | Posts WhatsApp Status (text or media) |
| **Channels/Newsletters** | Lists and posts to followed WhatsApp channels |

---

## REST API Endpoints (served on `:8080`)

These are called by `server/whatsapp.py` — you do not call them directly.

| Method | Endpoint | What it does |
|--------|----------|-------------|
| `GET` | `/api/chats` | List all chats with optional search |
| `GET` | `/api/messages` | List/search messages with filters |
| `GET` | `/api/channels` | List followed WhatsApp channels |
| `POST` | `/api/send-message` | Send a text message |
| `POST` | `/api/send-file` | Send a file with optional caption |
| `POST` | `/api/send-audio` | Send audio as a native voice note |
| `POST` | `/api/download-media` | Download media from a message |
| `POST` | `/api/delete-message` | Delete/revoke a message |
| `POST` | `/api/react` | Add or remove an emoji reaction |
| `POST` | `/api/mark-read` | Mark a message as read (blue ticks) |
| `POST` | `/api/set-presence` | Set typing or recording presence |
| `POST` | `/api/post-status` | Post a WhatsApp Status story |
| `POST` | `/api/create-group` | Create a new group or community |
| `GET` | `/api/group-info` | Get group metadata and member list |
| `GET` | `/api/group-invite-link` | Get or reset group invite link |
| `POST` | `/api/update-participants` | Add/remove/promote/demote members |
| `POST` | `/api/set-group-name` | Update group title |
| `POST` | `/api/set-group-topic` | Update group description |
| `POST` | `/api/set-group-photo` | Update group profile picture |
| `POST` | `/api/link-group-community` | Link a group to a community |
| `POST` | `/api/unlink-group-community` | Remove group from a community |
| `GET` | `/api/community-subgroups` | List all subgroups of a community |
| `POST` | `/api/block-contact` | Block or unblock a contact |
| `POST` | `/api/message/forward` | Manually forward a stored message (text or media) to another chat, group, or channel |
| `POST` | `/api/set-webhook` | Set the real-time incoming message webhook URL |
| `GET` | `/api/auth/status` | Check if WhatsApp account is connected/logged in and QR state |
| `GET` | `/api/auth/qr` | JSON status + base64 PNG data URL for active QR code |
| `GET` | `/api/auth/qr.png` | Raw PNG QR code image for pairing |
| `POST` | `/api/auth/relogin` | Trigger a fresh QR pairing session when logged out |
| `GET` | `/` | Live Login & Connection Status Web UI (with auto-refreshing QR when logged out) |
| `GET` | `/qr` | Compact QR pairing view (embedded by `login_ui.py`) |

---

## Files

| File | Purpose |
|------|---------|
| `main.go` | Entire bridge implementation — HTTP server, whatsmeow client, all endpoints |
| `go.mod` | Go module definition and dependency declarations |
| `go.sum` | Locked dependency checksums |
| `store/` | **Runtime-generated** — SQLite databases for session + messages (gitignored) |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `8080` | Port the HTTP server listens on |
| `QR_MODE` | `terminal` | `terminal` prints QR to stdout; `http` serves it at `/qr` |

---

## How it starts

**In Docker (production):**
```bash
docker-compose up
# Bridge starts automatically as the container CMD
```

**Locally (development):**
```bash
cd bridge/
go build -o whatsapp-bridge main.go
./whatsapp-bridge
# Scan the QR code with your WhatsApp → Linked Devices
```

> **First run:** Scan the QR code once. Session is saved to `store/whatsapp.db` and persists across restarts.
