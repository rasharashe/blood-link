import argparse
from pathlib import Path
from typing import Optional

from . import config
from .auth import hash_password
from .database import db_session, init_db


def bootstrap_super_admin(
    db_path: Path = config.DB_PATH,
    username: Optional[str] = None,
    password: Optional[str] = None,
    full_name: Optional[str] = None,
    phone: Optional[str] = None,
    update_existing: bool = False,
) -> bool:
    """
    Ensures an initial super_admin exists when credentials are configured in .env / environment.
    Does NOT seed any demo districts, locations, coordinators, or donors.
    """
    uname = (username or config.SUPER_ADMIN_USERNAME or "").strip().lower()
    pw = password if password is not None else config.SUPER_ADMIN_PASSWORD
    fname = (full_name or config.SUPER_ADMIN_FULL_NAME or "Super Admin").strip()
    ph = (phone or config.SUPER_ADMIN_PHONE or "0000000000").strip()

    if not uname or not pw:
        return False

    init_db(db_path)
    with db_session(db_path) as conn:
        existing_super = conn.execute(
            "SELECT id, username FROM users WHERE role = 'super_admin' ORDER BY id LIMIT 1"
        ).fetchone()
        if existing_super:
            if update_existing:
                conn.execute(
                    """
                    UPDATE users
                    SET username = ?, full_name = ?, phone = ?, password_hash = ?, is_active = 1
                    WHERE id = ?
                    """,
                    (uname, fname, ph, hash_password(pw), existing_super["id"]),
                )
                return True
            return False

        conn.execute(
            """
            INSERT INTO users (
                username, full_name, phone, password_hash, role,
                district_id, mandalam_id, panchayat_id, city_id, is_active
            ) VALUES (?, ?, ?, ?, 'super_admin', NULL, NULL, NULL, NULL, 1)
            """,
            (uname, fname, ph, hash_password(pw)),
        )
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update the BloodLink Super Admin account.")
    parser.add_argument("--username", help="Super Admin username (defaults to SUPER_ADMIN_USERNAME in .env)")
    parser.add_argument("--password", help="Super Admin password (defaults to SUPER_ADMIN_PASSWORD in .env)")
    parser.add_argument("--full-name", dest="full_name", help="Full name (defaults to SUPER_ADMIN_FULL_NAME in .env)")
    parser.add_argument("--phone", help="Phone number (defaults to SUPER_ADMIN_PHONE in .env)")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Update the existing Super Admin credentials/password if one already exists",
    )
    args = parser.parse_args()

    pw = args.password if args.password is not None else config.SUPER_ADMIN_PASSWORD
    if not pw or len(pw) < 6:
        raise SystemExit("Error: Set SUPER_ADMIN_PASSWORD (min 6 chars) in backend/.env or pass --password.")

    changed = bootstrap_super_admin(
        db_path=config.DB_PATH,
        username=args.username,
        password=pw,
        full_name=args.full_name,
        phone=args.phone,
        update_existing=args.reset,
    )
    uname = (args.username or config.SUPER_ADMIN_USERNAME).strip().lower()
    if changed:
        print(f"Super Admin '{uname}' is ready in {config.DB_PATH}")
    else:
        print(f"Super Admin already exists in {config.DB_PATH}. Pass --reset to update its credentials/password.")


if __name__ == "__main__":
    main()
