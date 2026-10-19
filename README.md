# Unified Messaging Hub (WhatsApp & Telegram MCP Server)

A modular, production-ready messaging gateway and Model Context Protocol (MCP) server for personal and business WhatsApp & Telegram automation.

---

## Architecture Overview

```
whatsapp-server/
├── whatsapp-bridge/        # Go whatsmeow WhatsApp Multi-Device REST bridge (:8080)
├── whatsapp-mcp-server/    # Dedicated FastMCP server for WhatsApp tools
├── telegram-mcp-server/    # Dedicated FastMCP server for Telegram accounts (Telethon)
├── unified_mcp.py          # Unified FastMCP entrypoint (WhatsApp + Telegram)
├── store/                  # Persistent SQLite DBs & Telethon .session files (gitignored)
├── Dockerfile              # Unified multi-stage container
├── docker-compose.yml      # Orchestration with persistent volume mounts
└── .github/workflows/      # Automated CI/CD build & Azure VM deployment
```

---

## LLM Client Configuration (No Confusion)

You can choose how you connect your AI agents (Claude Desktop, Cursor, ChatGPT, LangChain, etc.):

### Option 1: Telegram-Only Agent
If your agent only deals with Telegram, connect directly to `telegram-mcp-server`. The agent sees only Telegram tools:
```json
{
  "mcpServers": {
    "telegram": {
      "command": "python",
      "args": ["B:/whatsapp-server/telegram-mcp-server/main.py"],
      "env": {
        "TELEGRAM_API_ID": "12345678",
        "TELEGRAM_API_HASH": "abcdef0123456789...",
        "TELEGRAM_SESSION_NAME": "telegram_session"
      }
    }
  }
}
```

### Option 2: WhatsApp-Only Agent
If your agent only manages WhatsApp:
```json
{
  "mcpServers": {
    "whatsapp": {
      "command": "python",
      "args": ["B:/whatsapp-server/whatsapp-mcp-server/main.py"],
      "env": {
        "WHATSAPP_API_BASE_URL": "http://localhost:8080/api"
      }
    }
  }
}
```

### Option 3: Unified Agent (Cross-Channel Automation)
If your agent needs to coordinate across both networks (e.g., cross-posting, message forwarding), connect to `unified_mcp.py`.
Tools use clear, explicit prefixes so the LLM never gets confused:
- `whatsapp_send_message`, `whatsapp_list_chats`, `whatsapp_list_messages`, `whatsapp_search_contacts`, `whatsapp_send_file`
- `telegram_send_message`, `telegram_list_dialogs`, `telegram_get_history`, `telegram_search_messages`, `telegram_create_group`, `telegram_forward_messages`

```json
{
  "mcpServers": {
    "unified-messenger": {
      "command": "python",
      "args": ["B:/whatsapp-server/unified_mcp.py"]
    }
  }
}
```

---

## Telegram MCP Tools

| Tool | Description |
| :--- | :--- |
| `telegram_send_message` | Send message to @username, phone number, chat ID, or forum topic |
| `telegram_list_dialogs` | List recent Telegram chats, groups, channels, and DMs |
| `telegram_get_history` | Retrieve message history from any chat with pagination |
| `telegram_search_messages`| Search for keyword in a chat |
| `telegram_forward_messages`| Forward messages between chats |
| `telegram_delete_messages` | Delete messages (for everyone or for account only) |
| `telegram_get_chat_info` | Inspect group/user metadata, permissions, and participants count |
| `telegram_create_group` | Create supergroups and invite initial users |
| `telegram_add_participants`| Add contacts or users to a group |
| `telegram_get_invite_link` | Retrieve invite link (`t.me/...`) |
| `telegram_search_contacts` | Global search for Telegram users |
| `telegram_get_me` | Inspect current logged-in account identity |

---

## WhatsApp Bridge & REST API (Port 8080)

- `GET /` — Interactive web QR code pairing interface.
- `GET /api/auth/status` — Current WhatsApp login status (`{"connected": true, "logged_in": true}`).
- `POST /api/send` — Send message / media.
- `POST /api/group/create` — Create group.
- `POST /api/group/invite-link` — Get or revoke invite link.
- `POST /api/group/participants` — Add, remove, promote, or demote participants.
- `POST /api/message/delete` — Revoke / delete message for everyone.
- `POST /api/user/block` — Block / unblock contact.
- `POST /api/webhook/config` — Configure webhook URL for instant join/leave events & incoming messages.

---

## Running with Docker

```bash
docker compose up -d --build
```
Both the WhatsApp Go bridge and Python MCP environments will be ready. Session data is persisted inside `./store`.

---

## CI/CD Deployment with GitHub Actions
Every push to `main` executes `.github/workflows/deploy.yml`:
1. Verifies Go 1.24 bridge build with SQLite3 headers.
2. Validates Python syntax for WhatsApp MCP, Telegram MCP, and Unified MCP.
3. Automatically triggers deployment on your Azure VM via SSH.

---

## License
MIT
