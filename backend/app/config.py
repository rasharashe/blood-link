import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("BLOODLINK_DB_PATH", str(BASE_DIR / "bloodlink.db")))
SECRET_KEY = os.getenv("BLOODLINK_SECRET_KEY", "bloodlink-dev-secret-change-in-production-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days
DONATION_COOLDOWN_DAYS = 90
