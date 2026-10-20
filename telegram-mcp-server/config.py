import os
from pathlib import Path
from dotenv import load_dotenv

# Try loading from local directory, parent whatsapp-server directory, or root repo .env
env_path = Path(__file__).resolve().parent / ".env"
parent_env = Path(__file__).resolve().parent.parent / ".env"
root_env = Path(__file__).resolve().parent.parent.parent / ".env"

if root_env.exists():
    load_dotenv(root_env)
if parent_env.exists():
    load_dotenv(parent_env)
if env_path.exists():
    load_dotenv(env_path)

TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0") or "0")
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")

# Directory where .session SQLite files live
DEFAULT_SESSION_DIR = str(Path(__file__).resolve().parent.parent / "store" / "telegram")
TELEGRAM_SESSION_DIR = os.getenv("TELEGRAM_SESSION_DIR", DEFAULT_SESSION_DIR)
os.makedirs(TELEGRAM_SESSION_DIR, exist_ok=True)

# Default session name or string
TELEGRAM_SESSION_NAME = os.getenv("TELEGRAM_SESSION_NAME", "agent_session")
TELEGRAM_SESSION_STRING = os.getenv("TELEGRAM_SESSION_STRING", "")

# Account 2 (optional)
TELEGRAM_API_ID_2 = int(os.getenv("TELEGRAM_API_ID_2", "0") or "0")
TELEGRAM_API_HASH_2 = os.getenv("TELEGRAM_API_HASH_2", "")
TELEGRAM_SESSION_NAME_2 = os.getenv("TELEGRAM_SESSION_NAME_2", "rihan_session")
TELEGRAM_SESSION_STRING_2 = os.getenv("TELEGRAM_SESSION_STRING_2", "")

# SQLite Message Retention (days) - Default: 30 days (1 month). Set 0 to disable auto-cleanup.
TELEGRAM_MESSAGE_RETENTION_DAYS = int(os.getenv("TELEGRAM_MESSAGE_RETENTION_DAYS", "30") or "30")

# Telegram Official Bot Token (e.g. @SSBCoreAI_Defence_bot)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("DEFENCE_BOT_TOKEN", "")


