# WhatsApp Server & MCP Bridge

A high-performance, standalone WhatsApp REST bridge & Model Context Protocol (MCP) server built with Go ([whatsmeow](https://github.com/tulir/whatsmeow)) and Python.

## Overview
- **Go Bridge (`whatsapp-bridge/`)**: Connects directly to WhatsApp Multi-Device protocol, provides web QR pairing, webhook dispatching, persistent SQLite session storage, and a rich REST API.
- **Python MCP Server (`whatsapp-mcp-server/`)**: Exposes WhatsApp capabilities as standard MCP tools for LLMs (Claude, ChatGPT, LangChain, AutoGen).

---

## Features & REST API Endpoints

### 1. Authentication & Pairing
- `GET /` — Interactive web QR code pairing interface.
- `GET /api/auth/status` — Returns session connection and login state (`{"connected": bool, "logged_in": bool}`).

### 2. Messaging & Reactions
- `POST /api/send` — Send text message or media attachments.
- `POST /api/react` — React to a message with an emoji or remove reaction.
- `POST /api/mark-read` — Mark chat messages as read.
- `POST /api/presence` — Update presence status (`available`, `unavailable`, `composing`, `recording`, `paused`).
- `POST /api/download` — Download media attachments.

### 3. Chats & History Pagination
- `GET /api/chats` — List recent conversations and contacts.
- `GET /api/messages?chat_jid=...&limit=50&offset=0&before=...&after=...` — Deep pagination of stored message history.

### 4. Group Management
- `POST /api/group/create` — Create a new WhatsApp group (`{"subject": "Team", "participants": ["1234567890@s.whatsapp.net"]}`).
- `GET /api/group/info?jid=...` — Fetch complete group metadata, participant list, and admin roles.
- `POST /api/group/invite-link` — Retrieve or revoke group invite link (`action: "get"` or `"revoke"`).
- `POST /api/group/participants` — Add, remove, promote, or demote participants (`action: "add" | "remove" | "promote" | "demote"`).
- `POST /api/group/name` — Update group subject/name.
- `POST /api/group/topic` — Update group description/topic.
- `POST /api/group/photo` — Set or update group profile avatar.
- `POST /api/community/link` — Link a group to an existing WhatsApp Community.

### 5. Moderation & Safety
- `POST /api/message/delete` — Delete/revoke message for everyone (or group admin revoke).
- `POST /api/user/block` — Block or unblock contacts (`action: "block" | "unblock"`).

### 6. Webhooks & Real-time Events
- `POST /api/webhook/config` — Configure outbound webhook URL for instant event dispatch.
- **Supported Events**:
  - `incoming_message` — Real-time inbound messages.
  - `group_participant_join` — Instant notification when a user joins a group (including join reason / invite code).
  - `group_participant_leave` — Instant notification when a participant leaves or is removed.

---

## Quick Start with Docker

```bash
# Clone the repository
git clone https://github.com/A4anas3/whatsapp-server.git
cd whatsapp-server

# Build and start container
docker compose up -d --build

# Open pairing UI in your browser:
# http://localhost:8080
```

---

## CI/CD Deployment with GitHub Actions

This repository includes an automated workflow (`.github/workflows/deploy.yml`) that:
1. Validates Go compilation with SQLite3 headers on Ubuntu runners.
2. Checks Python MCP syntax and dependencies.
3. Automatically deploys to your remote server via SSH when pushing to `main`.

### Required GitHub Secrets:
Add the following in your GitHub repository under **Settings > Secrets and variables > Actions**:
- `SERVER_HOST`: Remote VM IP (Public IP or Tailscale IP)
- `SERVER_USER`: SSH username (e.g. `azureuser` or `ubuntu`)
- `SERVER_SSH_KEY`: Private SSH Key (`.pem` format)

---

## License
MIT
