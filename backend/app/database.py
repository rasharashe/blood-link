from contextlib import contextmanager
from datetime import date
from pathlib import Path
import re
import sqlite3
from typing import Any, Iterator, Mapping, Optional, Sequence, Tuple

from . import config
from .config import DB_PATH
from .schemas import normalize_phone

try:
    import psycopg
    from psycopg.rows import dict_row

    HAS_PSYCOPG = True
    DBIntegrityError: Tuple[type[BaseException], ...] = (
        sqlite3.IntegrityError,
        psycopg.IntegrityError,
    )
except ImportError:  # pragma: no cover - optional only if psycopg isn't installed
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]
    HAS_PSYCOPG = False
    DBIntegrityError = (sqlite3.IntegrityError,)

DBConnection = Any
DBRow = Mapping[str, Any]

_PG_NOW_SQL = "to_char(timezone('UTC', now()), 'YYYY-MM-DD HH24:MI:SS')"
_LIKE_RE = re.compile(r"\bLIKE\b", re.IGNORECASE)
_INSERT_INTO_RE = re.compile(r"^\s*INSERT\s+INTO\s+", re.IGNORECASE)


def is_postgres(db_path: Optional[Path] = None) -> bool:
    """
    Use PostgreSQL when DATABASE_URL is configured and callers are using the app's
    configured DB target (not a custom SQLite path passed by unit tests).
    """
    target_path = Path(db_path if db_path is not None else DB_PATH)
    return bool(config.DATABASE_URL) and target_path == Path(config.DB_PATH)


def translate_sql_for_postgres(sql: str) -> str:
    """
    Convert BloodLink's SQLite-style queries (`?`, `datetime('now')`, `LIKE`) into
    PostgreSQL-compatible SQL without touching characters inside single-quoted literals.
    """
    out: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            # Read full single-quoted literal (preserving '' escapes)
            start = i
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            literal = sql[start:i]
            # Special case: DEFAULT (datetime('now')) or datetime('now') outside literals
            out.append(literal)
        elif ch == "?":
            out.append("%s")
            i += 1
        else:
            # Scan unquoted chunk up to next quote or '?'
            start = i
            while i < n and sql[i] not in ("'", "?"):
                i += 1
            chunk = sql[start:i]
            chunk = _LIKE_RE.sub("ILIKE", chunk)
            out.append(chunk)

    translated = "".join(out)
    return translated.replace("datetime('now')", _PG_NOW_SQL)


class _PgCursorProxy:
    def __init__(self, rows: Optional[list[dict[str, Any]]] = None, lastrowid: Optional[int] = None, rowcount: int = 0):
        self._rows = rows or []
        self._index = 0
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def fetchone(self) -> Optional[dict[str, Any]]:
        if self._index >= len(self._rows):
            return None
        row = self._rows[self._index]
        self._index += 1
        return row

    def fetchall(self) -> list[dict[str, Any]]:
        if self._index == 0:
            self._index = len(self._rows)
            return list(self._rows)
        rest = self._rows[self._index :]
        self._index = len(self._rows)
        return rest


class _PgConnection:
    """Thin sqlite3.Connection-compatible wrapper around a psycopg v3 connection."""

    def __init__(self, dsn: str):
        if not HAS_PSYCOPG or psycopg is None:
            raise RuntimeError(
                "DATABASE_URL is set, but psycopg is not installed. Run `pip install 'psycopg[binary]'`."
            )
        self._conn = psycopg.connect(dsn, row_factory=dict_row)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> _PgCursorProxy:
        pg_sql = translate_sql_for_postgres(sql)
        is_insert = bool(_INSERT_INTO_RE.match(pg_sql)) and "RETURNING " not in pg_sql.upper()
        if is_insert:
            pg_sql = pg_sql.rstrip().rstrip(";") + " RETURNING id"

        with self._conn.cursor() as cur:
            cur.execute(pg_sql, tuple(params) if params else None)
            rows = cur.fetchall() if cur.description is not None else []
            lastrowid = rows[0]["id"] if is_insert and rows and "id" in rows[0] else None
            return _PgCursorProxy(rows=rows, lastrowid=lastrowid, rowcount=cur.rowcount)

    def executemany(self, sql: str, param_seq: Sequence[Sequence[Any]]) -> _PgCursorProxy:
        pg_sql = translate_sql_for_postgres(sql)
        items = [tuple(p) for p in param_seq]
        if not items:
            return _PgCursorProxy(rowcount=0)
        with self._conn.cursor() as cur:
            cur.executemany(pg_sql, items)
            return _PgCursorProxy(rowcount=cur.rowcount)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def get_connection(db_path: Optional[Path] = None) -> DBConnection:
    target_path = Path(db_path if db_path is not None else DB_PATH)
    if is_postgres(target_path):
        return _PgConnection(config.DATABASE_URL)

    conn = sqlite3.connect(str(target_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Optional[Path] = None) -> Iterator[DBConnection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _init_postgres_db(db_path: Path) -> None:
    statements = [
        f"""
        CREATE TABLE IF NOT EXISTS districts (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL}
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS mandalams (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            district_id INTEGER NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL},
            UNIQUE(name, district_id)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS panchayats (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            unit_type TEXT NOT NULL DEFAULT 'Panchayat'
                CHECK (unit_type IN ('Panchayat', 'Municipality', 'Corporation')),
            mandalam_id INTEGER NOT NULL REFERENCES mandalams(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL},
            UNIQUE(name, mandalam_id)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS cities (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            panchayat_id INTEGER NOT NULL REFERENCES panchayats(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL},
            UNIQUE(name, panchayat_id)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (
                role IN ('super_admin', 'district_admin', 'mandalam_coord', 'panchayat_coord', 'city_coord')
            ),
            district_id INTEGER REFERENCES districts(id) ON DELETE CASCADE,
            mandalam_id INTEGER REFERENCES mandalams(id) ON DELETE CASCADE,
            panchayat_id INTEGER REFERENCES panchayats(id) ON DELETE CASCADE,
            city_id INTEGER REFERENCES cities(id) ON DELETE CASCADE,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL}
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS donors (
            id SERIAL PRIMARY KEY,
            full_name TEXT NOT NULL,
            blood_group TEXT NOT NULL CHECK (
                blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')
            ),
            phone TEXT NOT NULL,
            phone_normalized TEXT,
            whatsapp TEXT,
            date_of_birth TEXT NOT NULL,
            age INTEGER NOT NULL CHECK (age >= 0 AND age <= 120),
            gender TEXT NOT NULL DEFAULT 'Male' CHECK (gender IN ('Male', 'Female', 'Other')),
            house_name TEXT DEFAULT '',
            city_id INTEGER NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
            address_note TEXT DEFAULT '',
            last_donated_date TEXT,
            is_available INTEGER NOT NULL DEFAULT 1,
            notes TEXT DEFAULT '',
            added_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL},
            updated_at TEXT NOT NULL DEFAULT {_PG_NOW_SQL}
        )
        """,
        "ALTER TABLE donors ADD COLUMN IF NOT EXISTS house_name TEXT DEFAULT ''",
        "ALTER TABLE donors ADD COLUMN IF NOT EXISTS phone_normalized TEXT",
        "CREATE INDEX IF NOT EXISTS idx_donors_city_bg ON donors(city_id, blood_group)",
        "CREATE INDEX IF NOT EXISTS idx_donors_available ON donors(is_available)",
        "CREATE INDEX IF NOT EXISTS idx_users_role_scope ON users(role, district_id, mandalam_id, panchayat_id, city_id)",
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_donors_phone_normalized
        ON donors(phone_normalized)
        WHERE phone_normalized IS NOT NULL AND phone_normalized != ''
        """,
    ]
    with db_session(db_path) as conn:
        for stmt in statements:
            conn.execute(stmt)


def init_db(db_path: Optional[Path] = None) -> None:
    target_path = Path(db_path if db_path is not None else DB_PATH)
    if is_postgres(target_path):
        _init_postgres_db(target_path)
        return

    target_path.parent.mkdir(parents=True, exist_ok=True)
    with db_session(target_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS districts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS mandalams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                district_id INTEGER NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(name, district_id)
            );

            CREATE TABLE IF NOT EXISTS panchayats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                unit_type TEXT NOT NULL DEFAULT 'Panchayat'
                    CHECK (unit_type IN ('Panchayat', 'Municipality', 'Corporation')),
                mandalam_id INTEGER NOT NULL REFERENCES mandalams(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(name, mandalam_id)
            );

            CREATE TABLE IF NOT EXISTS cities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                panchayat_id INTEGER NOT NULL REFERENCES panchayats(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(name, panchayat_id)
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (
                    role IN ('super_admin', 'district_admin', 'mandalam_coord', 'panchayat_coord', 'city_coord')
                ),
                district_id INTEGER REFERENCES districts(id) ON DELETE CASCADE,
                mandalam_id INTEGER REFERENCES mandalams(id) ON DELETE CASCADE,
                panchayat_id INTEGER REFERENCES panchayats(id) ON DELETE CASCADE,
                city_id INTEGER REFERENCES cities(id) ON DELETE CASCADE,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS donors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                blood_group TEXT NOT NULL CHECK (
                    blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')
                ),
                phone TEXT NOT NULL,
                phone_normalized TEXT,
                whatsapp TEXT,
                date_of_birth TEXT NOT NULL,
                age INTEGER NOT NULL CHECK (age >= 0 AND age <= 120),
                gender TEXT NOT NULL DEFAULT 'Male' CHECK (gender IN ('Male', 'Female', 'Other')),
                house_name TEXT DEFAULT '',
                city_id INTEGER NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
                address_note TEXT DEFAULT '',
                last_donated_date TEXT,
                is_available INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                added_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_donors_city_bg ON donors(city_id, blood_group);
            CREATE INDEX IF NOT EXISTS idx_donors_available ON donors(is_available);
            CREATE INDEX IF NOT EXISTS idx_users_role_scope ON users(role, district_id, mandalam_id, panchayat_id, city_id);
            """
        )

        # Migrate existing donors table if created before date_of_birth / phone_normalized existed
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(donors)").fetchall()}
        if "date_of_birth" not in cols:
            conn.execute("ALTER TABLE donors ADD COLUMN date_of_birth TEXT")
            rows = conn.execute("SELECT id, age FROM donors WHERE date_of_birth IS NULL").fetchall()
            this_year = date.today().year
            for r in rows:
                approx_year = this_year - int(r["age"] or 25)
                conn.execute(
                    "UPDATE donors SET date_of_birth = ? WHERE id = ?",
                    (f"{approx_year}-01-01", r["id"]),
                )

        if "phone_normalized" not in cols:
            conn.execute("ALTER TABLE donors ADD COLUMN phone_normalized TEXT")

        if "house_name" not in cols:
            conn.execute("ALTER TABLE donors ADD COLUMN house_name TEXT DEFAULT ''")

        table_sql_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='donors'"
        ).fetchone()
        if table_sql_row and "age >= 18" in (table_sql_row["sql"] or ""):
            conn.commit()
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.executescript(
                """
                CREATE TABLE donors_migrated (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    blood_group TEXT NOT NULL CHECK (
                        blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')
                    ),
                    phone TEXT NOT NULL,
                    phone_normalized TEXT,
                    whatsapp TEXT,
                    date_of_birth TEXT NOT NULL,
                    age INTEGER NOT NULL CHECK (age >= 0 AND age <= 120),
                    gender TEXT NOT NULL DEFAULT 'Male' CHECK (gender IN ('Male', 'Female', 'Other')),
                    house_name TEXT DEFAULT '',
                    city_id INTEGER NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
                    address_note TEXT DEFAULT '',
                    last_donated_date TEXT,
                    is_available INTEGER NOT NULL DEFAULT 1,
                    notes TEXT DEFAULT '',
                    added_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                INSERT INTO donors_migrated (
                    id, full_name, blood_group, phone, phone_normalized, whatsapp,
                    date_of_birth, age, gender, house_name, city_id, address_note,
                    last_donated_date, is_available, notes, added_by, created_at, updated_at
                )
                SELECT
                    id, full_name, blood_group, phone, phone_normalized, whatsapp,
                    date_of_birth, age, gender, COALESCE(house_name, ''), city_id, address_note,
                    last_donated_date, is_available, notes, added_by, created_at, updated_at
                FROM donors;
                DROP TABLE donors;
                ALTER TABLE donors_migrated RENAME TO donors;
                CREATE INDEX IF NOT EXISTS idx_donors_city_bg ON donors(city_id, blood_group);
                CREATE INDEX IF NOT EXISTS idx_donors_available ON donors(is_available);
                """
            )
            conn.execute("PRAGMA foreign_keys = ON;")

        missing_phone_rows = conn.execute(
            "SELECT id, phone FROM donors WHERE phone_normalized IS NULL OR phone_normalized = ''"
        ).fetchall()
        for r in missing_phone_rows:
            conn.execute(
                "UPDATE donors SET phone_normalized = ? WHERE id = ?",
                (normalize_phone(r["phone"]), r["id"]),
            )

        try:
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_donors_phone_normalized
                ON donors(phone_normalized)
                WHERE phone_normalized IS NOT NULL AND phone_normalized != ''
                """
            )
        except sqlite3.IntegrityError:
            pass
