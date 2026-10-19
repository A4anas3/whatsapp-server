"""
Manifest & Schema Generator for Consolidated Unified Messaging MCP Server (WhatsApp & Telegram).
Generates:
1. openai_tools.json: Streamlined OpenAI function-calling format compatible with GPT-4, Claude, Muse AI, and local LLMs.
2. tools_manifest.json: Categorized, human-readable directory of consolidated super-tools with parameter documentation.
"""
import os
import sys
import json
import shutil

sys.path.insert(0, os.path.dirname(__file__))
from unified_mcp import mcp

def generate():
    tools = mcp._tool_manager._tools
    print(f"Loaded {len(tools)} consolidated tools from Unified MCP.")

    openai_tools = []
    categorized_manifest = {
        "metadata": {
            "title": "Unified Messaging MCP Tools Hub (Streamlined)",
            "version": "3.0.0",
            "total_tools": len(tools),
            "telegram_tools_count": sum(1 for k in tools if k.startswith("telegram_")),
            "whatsapp_tools_count": sum(1 for k in tools if k.startswith("whatsapp_")),
        },
        "categories": {
            "telegram_messaging_and_media": [],
            "telegram_dialogs_and_history": [],
            "telegram_groups_and_forums": [],
            "telegram_moderation_and_bot": [],
            "whatsapp_messaging_and_voice": [],
            "whatsapp_chats_and_contacts": [],
            "whatsapp_groups_and_moderation": [],
            "whatsapp_system_and_channels": [],
        },
        "all_tools": {}
    }

    for name, tool_obj in sorted(tools.items()):
        desc = (tool_obj.description or "").strip()
        params = tool_obj.parameters or {"type": "object", "properties": {}}

        # 1. Build OpenAI Function Tool Format
        openai_tools.append({
            "type": "function",
            "function": {
                "name": name,
                "description": desc,
                "parameters": params
            }
        })

        # 2. Build Categorized Manifest
        tool_entry = {
            "name": name,
            "description": desc.split("\n")[0] if desc else "",
            "full_description": desc,
            "parameters": params
        }
        categorized_manifest["all_tools"][name] = tool_entry

        # Categorize
        if name in ["telegram_send_message", "telegram_message_action", "telegram_set_typing", "telegram_transcribe_voice"]:
            categorized_manifest["categories"]["telegram_messaging_and_media"].append(tool_entry)
        elif name in ["telegram_list_dialogs", "telegram_get_history", "telegram_search_messages", "telegram_download_media"]:
            categorized_manifest["categories"]["telegram_dialogs_and_history"].append(tool_entry)
        elif name in ["telegram_manage_chat", "telegram_forum_topic", "telegram_create_poll"]:
            categorized_manifest["categories"]["telegram_groups_and_forums"].append(tool_entry)
        elif name in ["telegram_user_settings", "telegram_bot_post", "telegram_get_status"]:
            categorized_manifest["categories"]["telegram_moderation_and_bot"].append(tool_entry)
        elif name in ["whatsapp_send_message", "whatsapp_message_action", "whatsapp_set_presence", "whatsapp_download_media", "whatsapp_transcribe_voice"]:
            categorized_manifest["categories"]["whatsapp_messaging_and_voice"].append(tool_entry)
        elif name in ["whatsapp_list_messages", "whatsapp_list_chats", "whatsapp_manage_contact"]:
            categorized_manifest["categories"]["whatsapp_chats_and_contacts"].append(tool_entry)
        elif name in ["whatsapp_manage_group"]:
            categorized_manifest["categories"]["whatsapp_groups_and_moderation"].append(tool_entry)
        elif name in ["whatsapp_channels_and_status", "whatsapp_get_status"]:
            categorized_manifest["categories"]["whatsapp_system_and_channels"].append(tool_entry)
        else:
            categorized_manifest["categories"].setdefault("other", []).append(tool_entry)

    # File destinations
    base_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.abspath(os.path.join(base_dir, ".."))

    wa_openai_path = os.path.join(base_dir, "openai_tools.json")
    wa_manifest_path = os.path.join(base_dir, "tools_manifest.json")
    root_openai_path = os.path.join(root_dir, "openai_tools.json")
    root_manifest_path = os.path.join(root_dir, "tools_manifest.json")

    with open(wa_openai_path, "w", encoding="utf-8") as f:
        json.dump(openai_tools, f, indent=2, ensure_ascii=False)
    with open(wa_manifest_path, "w", encoding="utf-8") as f:
        json.dump(categorized_manifest, f, indent=2, ensure_ascii=False)

    shutil.copyfile(wa_openai_path, root_openai_path)
    shutil.copyfile(wa_manifest_path, root_manifest_path)

    print(f"Generated {len(openai_tools)} consolidated tools into:")
    print(f" - {wa_openai_path}")
    print(f" - {wa_manifest_path}")
    print(f" - {root_openai_path}")
    print(f" - {root_manifest_path}")

if __name__ == "__main__":
    generate()
