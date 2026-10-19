import os
from pathlib import Path
from dotenv import load_dotenv

# Try loading from local directory or parent whatsapp-server directory
env_path = Path(__file__).resolve().parent / ".env"
parent_env = Path(__file__).resolve().parent.parent / ".env"

if env_path.exists():
    load_dotenv(env_path)
elif parent_env.exists():
    load_dotenv(parent_env)
else:
    load_dotenv()

TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")

# Directory where .session SQLite files live
DEFAULT_SESSION_DIR = str(Path(__file__).resolve().parent.parent / "store" / "telegram")
TELEGRAM_SESSION_DIR = os.getenv("TELEGRAM_SESSION_DIR", DEFAULT_SESSION_DIR)
os.makedirs(TELEGRAM_SESSION_DIR, exist_ok=True)

# Default session name or string
TELEGRAM_SESSION_NAME = os.getenv("TELEGRAM_SESSION_NAME", "telegram_session")
TELEGRAM_SESSION_STRING = os.getenv("TELEGRAM_SESSION_STRING", "")

# Account 2 (optional)
TELEGRAM_SESSION_NAME_2 = os.getenv("TELEGRAM_SESSION_NAME_2", "")
TELEGRAM_SESSION_STRING_2 = os.getenv("TELEGRAM_SESSION_STRING_2", "")
