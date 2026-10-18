# WhatsApp MCP Server

A standalone Model Context Protocol (MCP) server for personal WhatsApp accounts.

## Features
- Direct WhatsApp integration via whatsmeow Go bridge
- 12 pre-built tools: send_message, send_file, send_audio_message, search_contacts, list_messages, list_chats, get_chat, get_message_context, etc.
- SQLite message storage
- Automated CI/CD deployment over Tailscale mesh network

## CI/CD Deployment with Tailscale
This repository includes a GitHub Actions workflow (.github/workflows/deploy.yml) that securely deploys to your remote server over Tailscale.

### Required GitHub Secrets:
1. TAILSCALE_AUTHKEY - An auth key from your Tailscale admin console
2. SERVER_TAILSCALE_IP - The 100.x.y.z IP of your VPS on Tailscale
3. SERVER_USER - The SSH username (e.g. root or ubuntu)
4. SERVER_SSH_KEY - Private SSH key for accessing the VPS
