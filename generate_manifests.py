"""
Manifest & Schema Generator for Unified Messaging MCP Server (WhatsApp & Telegram).
Generates:
1. openai_tools.json: Industry standard OpenAI function-calling format compatible with GPT-4, Claude, Muse AI, and local LLMs.
2. tools_manifest.json: Categorized, human-readable directory of all available tools with parameter documentation.
"""
import os
import sys
import json
import shutil

sys.path.insert(0, os.path.dirname(__file__))
from unified_mcp import mcp

def generate():
    tools = mcp._tool_manager._tools
    print(f"Loaded {len(tools)} tools from Unified MCP.")

    openai_tools = []
    categorized_manifest = {
        "metadata": {
            "title": "Unified Messaging MCP Tools Hub",
            "version": "2.2.0",
            "total_tools": len(tools),
            "telegram_tools_count": sum(1 for k in tools if k.startswith("telegram_")),
            "whatsapp_tools_count": sum(1 for k in tools if k.startswith("whatsapp_")),
        },
        "categories": {
            "telegram_messaging": [],
            "telegram_groups_and_channels": [],
            "telegram_forum_topics": [],
            "telegram_contacts_and_profiles": [],
            "telegram_moderation_and_settings": [],
            "telegram_bot_api": [],
            "whatsapp_messaging": [],
            "whatsapp_media_and_voice": [],
            "whatsapp_groups_and_communities": [],
            "whatsapp_contacts_and_channels": [],
            "whatsapp_moderation_and_auth": [],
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
        if name in [
            "telegram_send_message", "telegram_send_file", "telegram_react_to_message",
            "telegram_set_typing", "telegram_mark_read", "telegram_get_history",
            "telegram_search_messages", "telegram_forward_messages", "telegram_delete_messages",
            "telegram_pin_message", "telegram_unpin_message", "telegram_edit_message",
            "telegram_transcribe_voice"
        ]:
            categorized_manifest["categories"]["telegram_messaging"].append(tool_entry)
        elif name in ["telegram_create_forum_topic", "telegram_edit_forum_topic", "telegram_get_forum_topics"]:
            categorized_manifest["categories"]["telegram_forum_topics"].append(tool_entry)
        elif name in [
            "telegram_create_group", "telegram_create_channel", "telegram_join_channel",
            "telegram_add_participants", "telegram_manage_participants", "telegram_get_invite_link",
            "telegram_set_chat_title", "telegram_set_chat_topic", "telegram_set_chat_photo",
            "telegram_create_poll", "telegram_list_dialogs", "telegram_get_chat_info"
        ]:
            categorized_manifest["categories"]["telegram_groups_and_channels"].append(tool_entry)
        elif name in ["telegram_search_contacts", "telegram_get_me", "telegram_get_user_profile"]:
            categorized_manifest["categories"]["telegram_contacts_and_profiles"].append(tool_entry)
        elif name in [
            "telegram_ban_and_clean_spammer", "telegram_leave_chat", "telegram_mute_chat",
            "telegram_unmute_chat", "telegram_block_user", "telegram_unblock_user",
            "telegram_get_transcriber_pool_status"
        ]:
            categorized_manifest["categories"]["telegram_moderation_and_settings"].append(tool_entry)
        elif name in ["telegram_bot_send_post", "telegram_bot_send_document", "telegram_bot_pin_message", "telegram_get_accounts_status"]:
            categorized_manifest["categories"]["telegram_bot_api"].append(tool_entry)
        elif name in [
            "whatsapp_send_message", "whatsapp_list_messages", "whatsapp_list_chats",
            "whatsapp_get_chat", "whatsapp_get_direct_chat_by_contact", "whatsapp_get_message_context",
            "whatsapp_get_last_interaction", "whatsapp_mark_as_read", "whatsapp_react_to_message",
            "whatsapp_set_presence", "whatsapp_send_bulk_messages"
        ]:
            categorized_manifest["categories"]["whatsapp_messaging"].append(tool_entry)
        elif name in ["whatsapp_send_file", "whatsapp_send_audio_message", "whatsapp_download_media", "whatsapp_transcribe_voice"]:
            categorized_manifest["categories"]["whatsapp_media_and_voice"].append(tool_entry)
        elif name in [
            "whatsapp_create_group", "whatsapp_get_group_info", "whatsapp_get_group_invite_link",
            "whatsapp_set_group_name", "whatsapp_set_group_topic", "whatsapp_set_group_photo",
            "whatsapp_update_group_participants", "whatsapp_link_group_to_community"
        ]:
            categorized_manifest["categories"]["whatsapp_groups_and_communities"].append(tool_entry)
        elif name in ["whatsapp_search_contacts", "whatsapp_get_contact_chats", "whatsapp_extract_group_contacts", "whatsapp_list_channels", "whatsapp_post_status"]:
            categorized_manifest["categories"]["whatsapp_contacts_and_channels"].append(tool_entry)
        elif name in ["whatsapp_ban_and_clean_spammer", "whatsapp_delete_message", "whatsapp_block_contact", "whatsapp_get_auth_status", "whatsapp_set_webhook_url"]:
            categorized_manifest["categories"]["whatsapp_moderation_and_auth"].append(tool_entry)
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

    print(f"Generated {len(openai_tools)} tools into:")
    print(f" - {wa_openai_path}")
    print(f" - {wa_manifest_path}")
    print(f" - {root_openai_path}")
    print(f" - {root_manifest_path}")

if __name__ == "__main__":
    generate()
