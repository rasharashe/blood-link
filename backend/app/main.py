from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
import sqlite3
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .auth import (
    ROLE_RANK,
    create_access_token,
    get_current_user,
    get_db,
    hash_password,
    row_to_user_out,
    verify_city_in_scope,
    verify_password,
)
from .config import DB_PATH, DONATION_COOLDOWN_DAYS
from .database import init_db
from .schemas import (
    BLOOD_GROUPS,
    COMPATIBLE_DONORS,
    AvailabilityPatch,
    BloodGroup,
    ChangePasswordRequest,
    CoordinatorStatusPatch,
    CreateCityRequest,
    CreateCoordinatorRequest,
    CreateMandalamRequest,
    CreatePanchayatRequest,
    DonorCreate,
    DonorOut,
    DonorUpdate,
    LoginRequest,
    LoginResponse,
    MarkDonatedRequest,
    UserOut,
    compute_age,
    compute_eligibility,
)
from .seed import seed_demo_data
from .importer import generate_sample_csv, generate_sample_xlsx, import_donors_from_file


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(DB_PATH)
    seed_demo_data(DB_PATH)
    yield


app = FastAPI(
    title="BloodLink API",
    description="Hierarchical Blood Donor Registry & Coordinator Portal (District -> Mandalam -> Panchayat -> City/Area)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _donor_row_to_out(row: sqlite3.Row) -> DonorOut:
    elig = compute_eligibility(
        row["last_donated_date"], bool(row["is_available"]), DONATION_COOLDOWN_DAYS
    )
    dob = row["date_of_birth"] or f"{date.today().year - int(row['age'])}-01-01"
    calculated_age = compute_age(dob)
    return DonorOut(
        id=row["id"],
        full_name=row["full_name"],
        blood_group=row["blood_group"],
        phone=row["phone"],
        whatsapp=row["whatsapp"],
        date_of_birth=dob,
        age=calculated_age,
        gender=row["gender"],
        city_id=row["city_id"],
        city_name=row["city_name"],
        panchayat_id=row["panchayat_id"],
        panchayat_name=row["panchayat_name"],
        mandalam_id=row["mandalam_id"],
        mandalam_name=row["mandalam_name"],
        district_id=row["district_id"],
        district_name=row["district_name"],
        address_note=row["address_note"] or "",
        last_donated_date=row["last_donated_date"],
        is_available=bool(row["is_available"]),
        is_eligible=elig["is_eligible"],
        can_donate_now=elig["can_donate_now"],
        days_since_donation=elig["days_since_donation"],
        days_until_eligible=elig["days_until_eligible"],
        next_eligible_date=elig["next_eligible_date"],
        notes=row["notes"] or "",
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


DONOR_SELECT = """
    SELECT
        dn.*,
        c.name AS city_name,
        p.id AS panchayat_id, p.name AS panchayat_name,
        m.id AS mandalam_id, m.name AS mandalam_name,
        d.id AS district_id, d.name AS district_name
    FROM donors dn
    JOIN cities c ON c.id = dn.city_id
    JOIN panchayats p ON p.id = c.panchayat_id
    JOIN mandalams m ON m.id = p.mandalam_id
    JOIN districts d ON d.id = m.district_id
"""


def _build_donor_scope_clause(
    conn: sqlite3.Connection,
    user: UserOut,
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
):
    clauses = ["d.id = ?"]
    params: list = [user.scope.district_id]

    if user.role == "city_coord":
        if mandalam_id is not None and mandalam_id != user.scope.mandalam_id:
            raise HTTPException(403, "City coordinators cannot search outside their assigned City/Area")
        if panchayat_id is not None and panchayat_id != user.scope.panchayat_id:
            raise HTTPException(403, "City coordinators cannot search outside their assigned City/Area")
        if city_id is not None and city_id != user.scope.city_id:
            raise HTTPException(403, "City coordinators cannot search outside their assigned City/Area")
        clauses.append("c.id = ?")
        params.append(user.scope.city_id)
        return clauses, params

    if user.role == "panchayat_coord":
        if mandalam_id is not None and mandalam_id != user.scope.mandalam_id:
            raise HTTPException(403, "Access denied: outside your assigned Panchayat")
        if panchayat_id is not None and panchayat_id != user.scope.panchayat_id:
            raise HTTPException(403, "Access denied: outside your assigned Panchayat")
        clauses.append("p.id = ?")
        params.append(user.scope.panchayat_id)
        if city_id is not None:
            verify_city_in_scope(conn, user, city_id)
            clauses.append("c.id = ?")
            params.append(city_id)
        return clauses, params

    if user.role == "mandalam_coord":
        if mandalam_id is not None and mandalam_id != user.scope.mandalam_id:
            raise HTTPException(403, "Access denied: outside your assigned Mandalam")
        clauses.append("m.id = ?")
        params.append(user.scope.mandalam_id)
    elif mandalam_id is not None:
        m_row = conn.execute(
            "SELECT id FROM mandalams WHERE id = ? AND district_id = ?",
            (mandalam_id, user.scope.district_id),
        ).fetchone()
        if not m_row:
            raise HTTPException(403, "Access denied: Mandalam is outside your District")
        clauses.append("m.id = ?")
        params.append(mandalam_id)

    if panchayat_id is not None:
        p_row = conn.execute(
            """
            SELECT p.id FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE p.id = ? AND m.district_id = ?
            """,
            (panchayat_id, user.scope.district_id),
        ).fetchone()
        if not p_row:
            raise HTTPException(403, "Access denied: Panchayat is outside your scope")
        if user.role == "mandalam_coord":
            in_m = conn.execute(
                "SELECT id FROM panchayats WHERE id = ? AND mandalam_id = ?",
                (panchayat_id, user.scope.mandalam_id),
            ).fetchone()
            if not in_m:
                raise HTTPException(403, "Access denied: Panchayat is outside your Mandalam")
        clauses.append("p.id = ?")
        params.append(panchayat_id)

    if city_id is not None:
        verify_city_in_scope(conn, user, city_id)
        clauses.append("c.id = ?")
        params.append(city_id)

    return clauses, params


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "bloodlink-api"}


@app.post("/api/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, conn: sqlite3.Connection = Depends(get_db)):
    username = payload.username.strip().lower()
    row = conn.execute("SELECT * FROM users WHERE lower(username) = ?", (username,)).fetchone()
    if not row or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not row["is_active"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your coordinator account is deactivated")

    user_out = row_to_user_out(conn, row)
    token = create_access_token(row["id"], row["role"])
    return LoginResponse(access_token=token, user=user_out)


@app.get("/api/auth/me", response_model=UserOut)
def get_me(current_user: UserOut = Depends(get_current_user)):
    return current_user


@app.post("/api/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (current_user.id,)).fetchone()
    if not verify_password(payload.current_password, row["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (hash_password(payload.new_password), current_user.id),
    )
    return {"message": "Password updated successfully"}


# ---------------- DONORS ----------------


@app.get("/api/donors", response_model=List[DonorOut])
def list_donors(
    blood_group: Optional[BloodGroup] = None,
    include_compatible: bool = False,
    q: Optional[str] = Query(default=None, max_length=100),
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
    only_available: bool = False,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    clauses, params = _build_donor_scope_clause(conn, current_user, mandalam_id, panchayat_id, city_id)

    if blood_group:
        if include_compatible:
            groups = COMPATIBLE_DONORS[blood_group]
            placeholders = ",".join("?" for _ in groups)
            clauses.append(f"dn.blood_group IN ({placeholders})")
            params.extend(groups)
        else:
            clauses.append("dn.blood_group = ?")
            params.append(blood_group)

    if q and q.strip():
        like_term = f"%{q.strip()}%"
        clauses.append("(dn.full_name LIKE ? OR dn.phone LIKE ? OR dn.address_note LIKE ? OR c.name LIKE ?)")
        params.extend([like_term, like_term, like_term, like_term])

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"{DONOR_SELECT} WHERE {where_sql} ORDER BY dn.is_available DESC, dn.updated_at DESC, dn.id DESC",
        params,
    ).fetchall()

    donors = [_donor_row_to_out(r) for r in rows]
    if only_available:
        donors = [d for d in donors if d.can_donate_now]
    return donors


@app.get("/api/donors/stats")
def donor_stats(
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    clauses, params = _build_donor_scope_clause(conn, current_user, mandalam_id, panchayat_id, city_id)
    where_sql = " AND ".join(clauses)
    rows = conn.execute(f"{DONOR_SELECT} WHERE {where_sql}", params).fetchall()
    donors = [_donor_row_to_out(r) for r in rows]

    by_blood_group = {bg: {"total": 0, "available_now": 0} for bg in BLOOD_GROUPS}
    available_now = 0
    cooldown_count = 0
    unavailable_count = 0

    for d in donors:
        by_blood_group[d.blood_group]["total"] += 1
        if d.can_donate_now:
            by_blood_group[d.blood_group]["available_now"] += 1
            available_now += 1
        elif not d.is_available:
            unavailable_count += 1
        else:
            cooldown_count += 1

    # Breakdown by next lower unit level for quick overview
    unit_breakdown = {}
    for d in donors:
        if current_user.role == "district_admin" and mandalam_id is None and panchayat_id is None and city_id is None:
            key = d.mandalam_name
        elif current_user.role in ("district_admin", "mandalam_coord") and panchayat_id is None and city_id is None:
            key = d.panchayat_name
        else:
            key = d.city_name
        entry = unit_breakdown.setdefault(key, {"name": key, "total": 0, "available_now": 0})
        entry["total"] += 1
        if d.can_donate_now:
            entry["available_now"] += 1

    return {
        "total_donors": len(donors),
        "available_now": available_now,
        "cooldown_count": cooldown_count,
        "unavailable_count": unavailable_count,
        "by_blood_group": by_blood_group,
        "unit_breakdown": sorted(unit_breakdown.values(), key=lambda x: (-x["available_now"], x["name"])),
    }


@app.get("/api/donors/import-template")
def download_import_template(
    format: str = Query(default="xlsx", pattern="^(xlsx|csv)$"),
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if format == "csv":
        data = generate_sample_csv(conn, current_user)
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="bloodlink_donors_sample.csv"'},
        )
    data = generate_sample_xlsx(conn, current_user)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="bloodlink_donors_sample.xlsx"'},
    )


@app.post("/api/donors/import")
async def bulk_import_donors(
    file: UploadFile = File(...),
    default_city_id: Optional[int] = Form(default=None),
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    content = await file.read()
    filename = file.filename or "upload.csv"
    return import_donors_from_file(
        conn=conn,
        user=current_user,
        filename=filename,
        content=content,
        default_city_id=default_city_id,
    )


@app.post("/api/donors", response_model=DonorOut, status_code=status.HTTP_201_CREATED)
def create_donor(
    payload: DonorCreate,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    verify_city_in_scope(conn, current_user, payload.city_id)

    whatsapp = (payload.whatsapp or "").strip() or payload.phone.strip()
    computed_age = compute_age(payload.date_of_birth)
    cur = conn.execute(
        """
        INSERT INTO donors (
            full_name, blood_group, phone, whatsapp, date_of_birth, age, gender,
            city_id, address_note, last_donated_date, is_available, notes, added_by
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.full_name.strip(),
            payload.blood_group,
            payload.phone.strip(),
            whatsapp,
            payload.date_of_birth,
            computed_age,
            payload.gender,
            payload.city_id,
            payload.address_note.strip(),
            payload.last_donated_date,
            1 if payload.is_available else 0,
            payload.notes.strip(),
            current_user.id,
        ),
    )
    row = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (cur.lastrowid,)).fetchone()
    return _donor_row_to_out(row)


def _get_scoped_donor_or_404(conn: sqlite3.Connection, user: UserOut, donor_id: int) -> sqlite3.Row:
    row = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (donor_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Donor not found")
    verify_city_in_scope(conn, user, row["city_id"])
    return row


@app.put("/api/donors/{donor_id}", response_model=DonorOut)
def update_donor(
    donor_id: int,
    payload: DonorUpdate,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    existing = _get_scoped_donor_or_404(conn, current_user, donor_id)
    new_city_id = payload.city_id if payload.city_id is not None else existing["city_id"]
    verify_city_in_scope(conn, current_user, new_city_id)

    data = payload.model_dump(exclude_unset=True)
    full_name = data.get("full_name", existing["full_name"]).strip()
    blood_group = data.get("blood_group", existing["blood_group"])
    phone = data.get("phone", existing["phone"]).strip()
    whatsapp = data.get("whatsapp", existing["whatsapp"])
    if whatsapp is not None:
        whatsapp = whatsapp.strip() or phone
    date_of_birth = data.get("date_of_birth") or existing["date_of_birth"]
    age = compute_age(date_of_birth) if date_of_birth else existing["age"]
    gender = data.get("gender", existing["gender"])
    address_note = data.get("address_note", existing["address_note"] or "").strip()
    last_donated_date = data.get("last_donated_date", existing["last_donated_date"])
    is_available = int(data["is_available"]) if "is_available" in data else existing["is_available"]
    notes = data.get("notes", existing["notes"] or "").strip()

    conn.execute(
        """
        UPDATE donors SET
            full_name = ?, blood_group = ?, phone = ?, whatsapp = ?, date_of_birth = ?, age = ?, gender = ?,
            city_id = ?, address_note = ?, last_donated_date = ?, is_available = ?, notes = ?,
            updated_at = datetime('now')
        WHERE id = ?
        """,
        (
            full_name,
            blood_group,
            phone,
            whatsapp,
            date_of_birth,
            age,
            gender,
            new_city_id,
            address_note,
            last_donated_date,
            is_available,
            notes,
            donor_id,
        ),
    )
    updated = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (donor_id,)).fetchone()
    return _donor_row_to_out(updated)


@app.patch("/api/donors/{donor_id}/availability", response_model=DonorOut)
def toggle_donor_availability(
    donor_id: int,
    payload: AvailabilityPatch,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    _get_scoped_donor_or_404(conn, current_user, donor_id)
    conn.execute(
        "UPDATE donors SET is_available = ?, updated_at = datetime('now') WHERE id = ?",
        (1 if payload.is_available else 0, donor_id),
    )
    updated = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (donor_id,)).fetchone()
    return _donor_row_to_out(updated)


@app.post("/api/donors/{donor_id}/mark-donated", response_model=DonorOut)
def mark_donor_donated(
    donor_id: int,
    payload: MarkDonatedRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    _get_scoped_donor_or_404(conn, current_user, donor_id)
    donated_dt = payload.donated_date or date.today().isoformat()
    conn.execute(
        "UPDATE donors SET last_donated_date = ?, updated_at = datetime('now') WHERE id = ?",
        (donated_dt, donor_id),
    )
    updated = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (donor_id,)).fetchone()
    return _donor_row_to_out(updated)


@app.delete("/api/donors/{donor_id}")
def delete_donor(
    donor_id: int,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    _get_scoped_donor_or_404(conn, current_user, donor_id)
    conn.execute("DELETE FROM donors WHERE id = ?", (donor_id,))
    return {"message": "Donor deleted"}


# ---------------- ORGANIZATION HIERARCHY ----------------


@app.get("/api/org/hierarchy")
def get_org_hierarchy(
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    district = conn.execute(
        "SELECT id, name FROM districts WHERE id = ?", (current_user.scope.district_id,)
    ).fetchone()

    if current_user.role == "district_admin":
        mandalams = conn.execute(
            "SELECT id, name, district_id FROM mandalams WHERE district_id = ? ORDER BY name",
            (current_user.scope.district_id,),
        ).fetchall()
        panchayats = conn.execute(
            """
            SELECT p.id, p.name, p.unit_type, p.mandalam_id
            FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE m.district_id = ?
            ORDER BY p.name
            """,
            (current_user.scope.district_id,),
        ).fetchall()
        cities = conn.execute(
            """
            SELECT c.id, c.name, c.panchayat_id,
                   COUNT(dn.id) AS donor_count
            FROM cities c
            JOIN panchayats p ON p.id = c.panchayat_id
            JOIN mandalams m ON m.id = p.mandalam_id
            LEFT JOIN donors dn ON dn.city_id = c.id
            WHERE m.district_id = ?
            GROUP BY c.id
            ORDER BY c.name
            """,
            (current_user.scope.district_id,),
        ).fetchall()
    elif current_user.role == "mandalam_coord":
        mandalams = conn.execute(
            "SELECT id, name, district_id FROM mandalams WHERE id = ?",
            (current_user.scope.mandalam_id,),
        ).fetchall()
        panchayats = conn.execute(
            "SELECT id, name, unit_type, mandalam_id FROM panchayats WHERE mandalam_id = ? ORDER BY name",
            (current_user.scope.mandalam_id,),
        ).fetchall()
        cities = conn.execute(
            """
            SELECT c.id, c.name, c.panchayat_id,
                   COUNT(dn.id) AS donor_count
            FROM cities c
            JOIN panchayats p ON p.id = c.panchayat_id
            LEFT JOIN donors dn ON dn.city_id = c.id
            WHERE p.mandalam_id = ?
            GROUP BY c.id
            ORDER BY c.name
            """,
            (current_user.scope.mandalam_id,),
        ).fetchall()
    elif current_user.role == "panchayat_coord":
        mandalams = conn.execute(
            "SELECT id, name, district_id FROM mandalams WHERE id = ?",
            (current_user.scope.mandalam_id,),
        ).fetchall()
        panchayats = conn.execute(
            "SELECT id, name, unit_type, mandalam_id FROM panchayats WHERE id = ?",
            (current_user.scope.panchayat_id,),
        ).fetchall()
        cities = conn.execute(
            """
            SELECT c.id, c.name, c.panchayat_id,
                   COUNT(dn.id) AS donor_count
            FROM cities c
            LEFT JOIN donors dn ON dn.city_id = c.id
            WHERE c.panchayat_id = ?
            GROUP BY c.id
            ORDER BY c.name
            """,
            (current_user.scope.panchayat_id,),
        ).fetchall()
    else:  # city_coord
        mandalams = conn.execute(
            "SELECT id, name, district_id FROM mandalams WHERE id = ?",
            (current_user.scope.mandalam_id,),
        ).fetchall()
        panchayats = conn.execute(
            "SELECT id, name, unit_type, mandalam_id FROM panchayats WHERE id = ?",
            (current_user.scope.panchayat_id,),
        ).fetchall()
        cities = conn.execute(
            """
            SELECT c.id, c.name, c.panchayat_id,
                   COUNT(dn.id) AS donor_count
            FROM cities c
            LEFT JOIN donors dn ON dn.city_id = c.id
            WHERE c.id = ?
            GROUP BY c.id
            """,
            (current_user.scope.city_id,),
        ).fetchall()

    return {
        "district": dict(district),
        "mandalams": [dict(r) for r in mandalams],
        "panchayats": [dict(r) for r in panchayats],
        "cities": [dict(r) for r in cities],
    }


@app.post("/api/org/mandalams", status_code=status.HTTP_201_CREATED)
def create_mandalam(
    payload: CreateMandalamRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if current_user.role != "district_admin":
        raise HTTPException(403, "Only District Admins can create Mandalams")
    try:
        cur = conn.execute(
            "INSERT INTO mandalams (name, district_id) VALUES (?, ?)",
            (payload.name.strip(), current_user.scope.district_id),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "A Mandalam with that name already exists in this District")
    row = conn.execute("SELECT id, name, district_id FROM mandalams WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


@app.post("/api/org/panchayats", status_code=status.HTTP_201_CREATED)
def create_panchayat(
    payload: CreatePanchayatRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if current_user.role not in ("district_admin", "mandalam_coord"):
        raise HTTPException(403, "Only District Admins or Mandalam Coordinators can create Panchayats")
    if current_user.role == "mandalam_coord" and payload.mandalam_id != current_user.scope.mandalam_id:
        raise HTTPException(403, "Cannot create Panchayat outside your assigned Mandalam")
    m_row = conn.execute(
        "SELECT id FROM mandalams WHERE id = ? AND district_id = ?",
        (payload.mandalam_id, current_user.scope.district_id),
    ).fetchone()
    if not m_row:
        raise HTTPException(404, "Mandalam not found in your District")

    try:
        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            (payload.name.strip(), payload.unit_type, payload.mandalam_id),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "A Panchayat/Municipality with that name already exists in this Mandalam")
    row = conn.execute(
        "SELECT id, name, unit_type, mandalam_id FROM panchayats WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return dict(row)


@app.post("/api/org/cities", status_code=status.HTTP_201_CREATED)
def create_city(
    payload: CreateCityRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot create new Cities/Areas")

    p_row = conn.execute(
        """
        SELECT p.id, p.mandalam_id, m.district_id
        FROM panchayats p
        JOIN mandalams m ON m.id = p.mandalam_id
        WHERE p.id = ?
        """,
        (payload.panchayat_id,),
    ).fetchone()
    if not p_row or p_row["district_id"] != current_user.scope.district_id:
        raise HTTPException(404, "Panchayat not found in your District")
    if current_user.role == "mandalam_coord" and p_row["mandalam_id"] != current_user.scope.mandalam_id:
        raise HTTPException(403, "Cannot create City/Area outside your assigned Mandalam")
    if current_user.role == "panchayat_coord" and p_row["id"] != current_user.scope.panchayat_id:
        raise HTTPException(403, "Cannot create City/Area outside your assigned Panchayat")

    try:
        cur = conn.execute(
            "INSERT INTO cities (name, panchayat_id) VALUES (?, ?)",
            (payload.name.strip(), payload.panchayat_id),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "A City/Area with that name already exists in this Panchayat")
    row = conn.execute(
        "SELECT id, name, panchayat_id, 0 AS donor_count FROM cities WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return dict(row)


# ---------------- COORDINATORS ----------------


@app.get("/api/coordinators", response_model=List[UserOut])
def list_coordinators(
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot manage coordinator accounts")

    if current_user.role == "panchayat_coord":
        rows = conn.execute(
            "SELECT * FROM users WHERE panchayat_id = ? AND role = 'city_coord' ORDER BY created_at DESC",
            (current_user.scope.panchayat_id,),
        ).fetchall()
    elif current_user.role == "mandalam_coord":
        rows = conn.execute(
            """
            SELECT * FROM users
            WHERE mandalam_id = ? AND role IN ('panchayat_coord', 'city_coord')
            ORDER BY created_at DESC
            """,
            (current_user.scope.mandalam_id,),
        ).fetchall()
    else:  # district_admin
        rows = conn.execute(
            """
            SELECT * FROM users
            WHERE district_id = ? AND role IN ('mandalam_coord', 'panchayat_coord', 'city_coord')
            ORDER BY created_at DESC
            """,
            (current_user.scope.district_id,),
        ).fetchall()

    return [row_to_user_out(conn, r) for r in rows]


@app.post("/api/coordinators", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_coordinator(
    payload: CreateCoordinatorRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot create coordinator accounts")
    if ROLE_RANK[payload.role] >= ROLE_RANK[current_user.role]:
        raise HTTPException(403, "You can only create coordinators strictly below your own tier")

    district_id = current_user.scope.district_id
    mandalam_id = None
    panchayat_id = None
    city_id = None

    if payload.role == "mandalam_coord":
        if not payload.mandalam_id:
            raise HTTPException(400, "mandalam_id is required for a Mandalam Coordinator")
        m = conn.execute(
            "SELECT id FROM mandalams WHERE id = ? AND district_id = ?",
            (payload.mandalam_id, district_id),
        ).fetchone()
        if not m:
            raise HTTPException(404, "Mandalam not found in your District")
        mandalam_id = m["id"]

    elif payload.role == "panchayat_coord":
        if not payload.panchayat_id:
            raise HTTPException(400, "panchayat_id is required for a Panchayat Coordinator")
        p = conn.execute(
            """
            SELECT p.id, p.mandalam_id, m.district_id
            FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE p.id = ?
            """,
            (payload.panchayat_id,),
        ).fetchone()
        if not p or p["district_id"] != district_id:
            raise HTTPException(404, "Panchayat not found in your District")
        if current_user.role == "mandalam_coord" and p["mandalam_id"] != current_user.scope.mandalam_id:
            raise HTTPException(403, "Cannot assign coordinator outside your Mandalam")
        mandalam_id = p["mandalam_id"]
        panchayat_id = p["id"]

    elif payload.role == "city_coord":
        if not payload.city_id:
            raise HTTPException(400, "city_id is required for a City/Area Coordinator")
        city_info = verify_city_in_scope(conn, current_user, payload.city_id)
        mandalam_id = city_info["mandalam_id"]
        panchayat_id = city_info["panchayat_id"]
        city_id = city_info["city_id"]

    username = payload.username.strip().lower()
    try:
        cur = conn.execute(
            """
            INSERT INTO users (
                username, full_name, phone, password_hash, role,
                district_id, mandalam_id, panchayat_id, city_id, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                payload.full_name.strip(),
                payload.phone.strip(),
                hash_password(payload.password),
                payload.role,
                district_id,
                mandalam_id,
                panchayat_id,
                city_id,
                current_user.id,
            ),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already exists")

    row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_user_out(conn, row)


@app.patch("/api/coordinators/{coord_id}/status", response_model=UserOut)
def update_coordinator_status(
    coord_id: int,
    payload: CoordinatorStatusPatch,
    current_user: UserOut = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot manage coordinator accounts")

    target = conn.execute("SELECT * FROM users WHERE id = ?", (coord_id,)).fetchone()
    if not target:
        raise HTTPException(404, "Coordinator not found")
    if ROLE_RANK[target["role"]] >= ROLE_RANK[current_user.role]:
        raise HTTPException(403, "Cannot modify a coordinator at or above your tier")
    if target["district_id"] != current_user.scope.district_id:
        raise HTTPException(403, "Access denied: outside your District")
    if current_user.role == "mandalam_coord" and target["mandalam_id"] != current_user.scope.mandalam_id:
        raise HTTPException(403, "Access denied: outside your Mandalam")
    if current_user.role == "panchayat_coord" and target["panchayat_id"] != current_user.scope.panchayat_id:
        raise HTTPException(403, "Access denied: outside your Panchayat")

    conn.execute(
        "UPDATE users SET is_active = ? WHERE id = ?",
        (1 if payload.is_active else 0, coord_id),
    )
    updated = conn.execute("SELECT * FROM users WHERE id = ?", (coord_id,)).fetchone()
    return row_to_user_out(conn, updated)


# ---------------- STATIC FRONTEND (PRODUCTION / SINGLE-PORT) ----------------

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target = (FRONTEND_DIST / full_path).resolve()
        if full_path and target.is_file() and str(target).startswith(str(FRONTEND_DIST.resolve())):
            return FileResponse(str(target))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

