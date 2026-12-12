from datetime import datetime, timedelta, timezone
from typing import Optional
import sqlite3

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, DB_PATH, SECRET_KEY
from .database import get_connection
from .schemas import UserOut, UserScopeInfo

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_RANK = {
    "super_admin": 5,
    "district_admin": 4,
    "mandalam_coord": 3,
    "panchayat_coord": 2,
    "city_coord": 1,
}


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: int, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "role": role, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def row_to_user_out(conn: sqlite3.Connection, row: sqlite3.Row) -> UserOut:
    if row["district_id"] is None:
        scope = UserScopeInfo()
    else:
        scope_row = conn.execute(
            """
            SELECT
                d.id AS district_id, d.name AS district_name,
                m.id AS mandalam_id, m.name AS mandalam_name,
                p.id AS panchayat_id, p.name AS panchayat_name,
                c.id AS city_id, c.name AS city_name
            FROM districts d
            LEFT JOIN mandalams m ON m.id = ?
            LEFT JOIN panchayats p ON p.id = ?
            LEFT JOIN cities c ON c.id = ?
            WHERE d.id = ?
            """,
            (row["mandalam_id"], row["panchayat_id"], row["city_id"], row["district_id"]),
        ).fetchone()

        scope = UserScopeInfo(
            district_id=scope_row["district_id"] if scope_row else None,
            district_name=scope_row["district_name"] if scope_row else None,
            mandalam_id=scope_row["mandalam_id"] if scope_row else None,
            mandalam_name=scope_row["mandalam_name"] if scope_row else None,
            panchayat_id=scope_row["panchayat_id"] if scope_row else None,
            panchayat_name=scope_row["panchayat_name"] if scope_row else None,
            city_id=scope_row["city_id"] if scope_row else None,
            city_name=scope_row["city_name"] if scope_row else None,
        )
    return UserOut(
        id=row["id"],
        username=row["username"],
        full_name=row["full_name"],
        phone=row["phone"],
        role=row["role"],
        is_active=bool(row["is_active"]),
        scope=scope,
        created_at=row["created_at"],
    )


def get_db():
    conn = get_connection(DB_PATH)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    conn: sqlite3.Connection = Depends(get_db),
) -> UserOut:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row or not row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or not found",
        )
    return row_to_user_out(conn, row)


def verify_city_in_scope(conn: sqlite3.Connection, user: UserOut, city_id: int) -> sqlite3.Row:
    city = conn.execute(
        """
        SELECT
            c.id AS city_id, c.name AS city_name,
            p.id AS panchayat_id, p.name AS panchayat_name,
            m.id AS mandalam_id, m.name AS mandalam_name,
            d.id AS district_id, d.name AS district_name
        FROM cities c
        JOIN panchayats p ON p.id = c.panchayat_id
        JOIN mandalams m ON m.id = p.mandalam_id
        JOIN districts d ON d.id = m.district_id
        WHERE c.id = ?
        """,
        (city_id,),
    ).fetchone()
    if not city:
        raise HTTPException(status_code=404, detail="City/Area not found")

    if user.role == "super_admin":
        return city
    if user.role == "city_coord" and city["city_id"] != user.scope.city_id:
        raise HTTPException(status_code=403, detail="Access denied: outside your assigned City/Area")
    if user.role == "panchayat_coord" and city["panchayat_id"] != user.scope.panchayat_id:
        raise HTTPException(status_code=403, detail="Access denied: outside your assigned Panchayat")
    if user.role == "mandalam_coord" and city["mandalam_id"] != user.scope.mandalam_id:
        raise HTTPException(status_code=403, detail="Access denied: outside your assigned Mandalam")
    if user.role == "district_admin" and city["district_id"] != user.scope.district_id:
        raise HTTPException(status_code=403, detail="Access denied: outside your assigned District")
    return city
