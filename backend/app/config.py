import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

_raw_db_url = os.getenv("DATABASE_URL", "").strip()
if _raw_db_url.startswith("postgres://"):
    _raw_db_url = "postgresql://" + _raw_db_url[len("postgres://") :]

DATABASE_URL = _raw_db_url
DB_PATH = Path(os.getenv("BLOODLINK_DB_PATH", str(BASE_DIR / "bloodlink.db")))
SECRET_KEY = os.getenv("BLOODLINK_SECRET_KEY", "bloodlink-dev-secret-change-in-production-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days
DONATION_COOLDOWN_DAYS = 90

SUPER_ADMIN_USERNAME = os.getenv("SUPER_ADMIN_USERNAME", "superadmin").strip().lower()
SUPER_ADMIN_PASSWORD = os.getenv("SUPER_ADMIN_PASSWORD", "")
SUPER_ADMIN_FULL_NAME = os.getenv("SUPER_ADMIN_FULL_NAME", "Super Admin").strip()
SUPER_ADMIN_PHONE = os.getenv("SUPER_ADMIN_PHONE", "0000000000").strip()
