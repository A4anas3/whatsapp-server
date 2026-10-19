"""
Unified Messaging MCP Server (WhatsApp + Telegram)
Exposes both WhatsApp tools and Telegram tools under clean, unambiguous prefixes:
- whatsapp_* : Consolidated suite of 18 tools for WhatsApp messaging, groups, channels, contacts, moderation, and auth
- telegram_* : Consolidated suite of 21 tools for Telegram MTProto 1-on-1, channels, groups, topics, polls, muting, and bot management
"""
import os
import sys
import importlib.util

# Ensure sub-server paths are in sys.path
wa_dir = os.path.join(os.path.dirname(__file__), "whatsapp-mcp-server")
tg_dir = os.path.join(os.path.dirname(__file__), "telegram-mcp-server")

if wa_dir not in sys.path:
    sys.path.insert(0, wa_dir)
if tg_dir not in sys.path:
    sys.path.insert(0, tg_dir)

try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("unified-messaging-hub")
except (ImportError, ModuleNotFoundError):
    from mcp.server.mcpserver import MCPServer
    mcp = MCPServer("unified-messaging-hub")

# -------------------------------------------------------------
# 1. Telegram Tools (29 Tools via telegram-mcp-server)
# -------------------------------------------------------------
spec_tg = importlib.util.spec_from_file_location("tg_main", os.path.join(tg_dir, "main.py"))
tg_main = importlib.util.module_from_spec(spec_tg)
sys.modules["tg_main"] = tg_main
spec_tg.loader.exec_module(tg_main)

# Register all 29 tools from telegram MCP server
for tool_obj in tg_main.mcp._tool_manager._tools.values():
    mcp.add_tool(tool_obj.fn)

# -------------------------------------------------------------
# 2. WhatsApp Tools (30 Tools via whatsapp-mcp-server)
# -------------------------------------------------------------
spec_wa = importlib.util.spec_from_file_location("wa_main", os.path.join(wa_dir, "main.py"))
wa_main = importlib.util.module_from_spec(spec_wa)
sys.modules["wa_main"] = wa_main
spec_wa.loader.exec_module(wa_main)

# Register all 30 tools from WhatsApp MCP server with whatsapp_ prefix
for tool_obj in wa_main.mcp._tool_manager._tools.values():
    tool_name = tool_obj.name
    prefixed_name = f"whatsapp_{tool_name}" if not tool_name.startswith("whatsapp_") else tool_name
    mcp.add_tool(tool_obj.fn, name=prefixed_name, description=tool_obj.description)

if __name__ == "__main__":
    mcp.run()
