from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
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
from .database import DBConnection, DBIntegrityError, DBRow, init_db, is_postgres
from .schemas import (
    BLOOD_GROUPS,
    COMPATIBLE_DONORS,
    AvailabilityPatch,
    BloodGroup,
    ChangePasswordRequest,
    CoordinatorStatusPatch,
    CreateCityRequest,
    CreateCoordinatorRequest,
    CreateDistrictRequest,
    CreateMandalamRequest,
    CreatePanchayatRequest,
    DonorCreate,
    DonorOut,
    DonorPageOut,
    DonorUpdate,
    LoginRequest,
    LoginResponse,
    MarkDonatedRequest,
    UpdateUserRequest,
    UserOut,
    compute_age,
    compute_eligibility,
    normalize_phone,
)
from .bootstrap import bootstrap_super_admin
from .importer import generate_sample_csv, generate_sample_xlsx, import_donors_from_file


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(DB_PATH)
    bootstrap_super_admin(DB_PATH)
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


def _donor_row_to_out(row: DBRow) -> DonorOut:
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
        house_name=row["house_name"] or "",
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


DONOR_FROM = """
    FROM donors dn
    JOIN cities c ON c.id = dn.city_id
    JOIN panchayats p ON p.id = c.panchayat_id
    JOIN mandalams m ON m.id = p.mandalam_id
    JOIN districts d ON d.id = m.district_id
"""

DONOR_SELECT = f"""
    SELECT
        dn.*,
        c.name AS city_name,
        p.id AS panchayat_id, p.name AS panchayat_name,
        m.id AS mandalam_id, m.name AS mandalam_name,
        d.id AS district_id, d.name AS district_name
    {DONOR_FROM}
"""


def _build_donor_scope_clause(
    conn: DBConnection,
    user: UserOut,
    district_id: Optional[int] = None,
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
):
    if user.role == "super_admin":
        clauses = ["1=1"]
        params: list = []
        if district_id is not None:
            d_row = conn.execute("SELECT id FROM districts WHERE id = ?", (district_id,)).fetchone()
            if not d_row:
                raise HTTPException(404, "District not found")
            clauses.append("d.id = ?")
            params.append(district_id)
    else:
        if district_id is not None and district_id != user.scope.district_id:
            raise HTTPException(403, "Access denied: outside your assigned District")
        clauses = ["d.id = ?"]
        params = [user.scope.district_id]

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
        if user.role == "super_admin":
            m_row = conn.execute("SELECT id FROM mandalams WHERE id = ?", (mandalam_id,)).fetchone()
        else:
            m_row = conn.execute(
                "SELECT id FROM mandalams WHERE id = ? AND district_id = ?",
                (mandalam_id, user.scope.district_id),
            ).fetchone()
        if not m_row:
            raise HTTPException(403, "Access denied: Mandalam is outside your District")
        clauses.append("m.id = ?")
        params.append(mandalam_id)

    if panchayat_id is not None:
        if user.role == "super_admin":
            p_row = conn.execute("SELECT id FROM panchayats WHERE id = ?", (panchayat_id,)).fetchone()
        else:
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
def health(conn: DBConnection = Depends(get_db)):
    conn.execute("SELECT 1").fetchone()
    return {
        "status": "ok",
        "service": "bloodlink-api",
        "database": "postgresql" if is_postgres(DB_PATH) else "sqlite",
    }


@app.post("/api/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, conn: DBConnection = Depends(get_db)):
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
    conn: DBConnection = Depends(get_db),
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


def _build_donor_query_filters(
    conn: DBConnection,
    current_user: UserOut,
    blood_group: Optional[BloodGroup] = None,
    include_compatible: bool = False,
    q: Optional[str] = None,
    district_id: Optional[int] = None,
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
):
    clauses, params = _build_donor_scope_clause(
        conn, current_user, district_id, mandalam_id, panchayat_id, city_id
    )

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
        clauses.append("(dn.full_name LIKE ? OR dn.house_name LIKE ? OR dn.phone LIKE ? OR dn.address_note LIKE ? OR c.name LIKE ?)")
        params.extend([like_term, like_term, like_term, like_term, like_term])

    return " AND ".join(clauses), params


@app.get("/api/donors", response_model=List[DonorOut])
def list_donors(
    blood_group: Optional[BloodGroup] = None,
    include_compatible: bool = False,
    q: Optional[str] = Query(default=None, max_length=100),
    district_id: Optional[int] = None,
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
    only_available: bool = False,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    where_sql, params = _build_donor_query_filters(
        conn, current_user, blood_group, include_compatible, q, district_id, mandalam_id, panchayat_id, city_id
    )
    rows = conn.execute(
        f"{DONOR_SELECT} WHERE {where_sql} ORDER BY dn.is_available DESC, dn.updated_at DESC, dn.id DESC",
        params,
    ).fetchall()

    donors = [_donor_row_to_out(r) for r in rows]
    if only_available:
        donors = [d for d in donors if d.can_donate_now]
    return donors


@app.get("/api/donors/paginated", response_model=DonorPageOut)
def list_donors_paginated(
    blood_group: Optional[BloodGroup] = None,
    include_compatible: bool = False,
    q: Optional[str] = Query(default=None, max_length=100),
    district_id: Optional[int] = None,
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
    only_available: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=200),
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    where_sql, params = _build_donor_query_filters(
        conn, current_user, blood_group, include_compatible, q, district_id, mandalam_id, panchayat_id, city_id
    )

    if only_available:
        rows = conn.execute(
            f"{DONOR_SELECT} WHERE {where_sql} ORDER BY dn.is_available DESC, dn.updated_at DESC, dn.id DESC",
            params,
        ).fetchall()
        filtered = [d for d in (_donor_row_to_out(r) for r in rows) if d.can_donate_now]
        total = len(filtered)
        total_pages = max(1, (total + page_size - 1) // page_size)
        effective_page = min(page, total_pages)
        offset = (effective_page - 1) * page_size
        return DonorPageOut(
            items=filtered[offset : offset + page_size],
            total=total,
            page=effective_page,
            page_size=page_size,
            total_pages=total_pages,
        )

    count_row = conn.execute(
        f"SELECT COUNT(*) AS cnt {DONOR_FROM} WHERE {where_sql}",
        params,
    ).fetchone()
    total = int(count_row["cnt"]) if count_row else 0
    total_pages = max(1, (total + page_size - 1) // page_size)
    effective_page = min(page, total_pages)
    offset = (effective_page - 1) * page_size

    rows = conn.execute(
        f"{DONOR_SELECT} WHERE {where_sql} ORDER BY dn.is_available DESC, dn.updated_at DESC, dn.id DESC LIMIT ? OFFSET ?",
        [*params, page_size, offset],
    ).fetchall()

    return DonorPageOut(
        items=[_donor_row_to_out(r) for r in rows],
        total=total,
        page=effective_page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/donors/stats")
def donor_stats(
    district_id: Optional[int] = None,
    mandalam_id: Optional[int] = None,
    panchayat_id: Optional[int] = None,
    city_id: Optional[int] = None,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    clauses, params = _build_donor_scope_clause(
        conn, current_user, district_id, mandalam_id, panchayat_id, city_id
    )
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
        if current_user.role == "super_admin" and district_id is None and mandalam_id is None and panchayat_id is None and city_id is None:
            key = d.district_name
        elif current_user.role in ("super_admin", "district_admin") and mandalam_id is None and panchayat_id is None and city_id is None:
            key = d.mandalam_name
        elif current_user.role in ("super_admin", "district_admin", "mandalam_coord") and panchayat_id is None and city_id is None:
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
    conn: DBConnection = Depends(get_db),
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
    create_missing_areas: bool = Form(default=False),
    default_panchayat_id: Optional[int] = Form(default=None),
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    content = await file.read()
    filename = file.filename or "upload.csv"
    return import_donors_from_file(
        conn=conn,
        user=current_user,
        filename=filename,
        content=content,
        default_city_id=default_city_id,
        create_missing_areas=create_missing_areas,
        default_panchayat_id=default_panchayat_id,
    )


@app.post("/api/donors", response_model=DonorOut, status_code=status.HTTP_201_CREATED)
def create_donor(
    payload: DonorCreate,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    verify_city_in_scope(conn, current_user, payload.city_id)

    clean_phone = payload.phone.strip()
    norm_phone = normalize_phone(clean_phone)
    dup = conn.execute(
        "SELECT id FROM donors WHERE phone_normalized = ? OR phone = ?",
        (norm_phone, clean_phone),
    ).fetchone()
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"A donor with mobile number {clean_phone} is already registered",
        )

    whatsapp = (payload.whatsapp or "").strip() or clean_phone
    computed_age = compute_age(payload.date_of_birth)
    try:
        cur = conn.execute(
            """
            INSERT INTO donors (
                full_name, blood_group, phone, phone_normalized, whatsapp, date_of_birth, age, gender,
                house_name, city_id, address_note, last_donated_date, is_available, notes, added_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.full_name.strip(),
                payload.blood_group,
                clean_phone,
                norm_phone,
                whatsapp,
                payload.date_of_birth,
                computed_age,
                payload.gender,
                payload.house_name.strip(),
                payload.city_id,
                payload.address_note.strip(),
                payload.last_donated_date,
                1 if payload.is_available else 0,
                payload.notes.strip(),
                current_user.id,
            ),
        )
    except DBIntegrityError:
        raise HTTPException(
            status_code=409,
            detail=f"A donor with mobile number {clean_phone} is already registered",
        )
    row = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (cur.lastrowid,)).fetchone()
    return _donor_row_to_out(row)


def _get_scoped_donor_or_404(conn: DBConnection, user: UserOut, donor_id: int) -> DBRow:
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
    conn: DBConnection = Depends(get_db),
):
    existing = _get_scoped_donor_or_404(conn, current_user, donor_id)
    new_city_id = payload.city_id if payload.city_id is not None else existing["city_id"]
    verify_city_in_scope(conn, current_user, new_city_id)

    data = payload.model_dump(exclude_unset=True)
    full_name = data.get("full_name", existing["full_name"]).strip()
    blood_group = data.get("blood_group", existing["blood_group"])
    phone = data.get("phone", existing["phone"]).strip()
    norm_phone = normalize_phone(phone)
    dup = conn.execute(
        "SELECT id FROM donors WHERE (phone_normalized = ? OR phone = ?) AND id != ?",
        (norm_phone, phone, donor_id),
    ).fetchone()
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Another donor with mobile number {phone} is already registered",
        )

    whatsapp = data.get("whatsapp", existing["whatsapp"])
    if whatsapp is not None:
        whatsapp = whatsapp.strip() or phone
    date_of_birth = data.get("date_of_birth") or existing["date_of_birth"]
    age = compute_age(date_of_birth) if date_of_birth else existing["age"]
    gender = data.get("gender", existing["gender"])
    house_name = (data.get("house_name") if data.get("house_name") is not None else (existing["house_name"] or "")).strip()
    address_note = data.get("address_note", existing["address_note"] or "").strip()
    last_donated_date = data.get("last_donated_date", existing["last_donated_date"])
    is_available = int(data["is_available"]) if "is_available" in data else existing["is_available"]
    notes = data.get("notes", existing["notes"] or "").strip()

    try:
        conn.execute(
            """
            UPDATE donors SET
                full_name = ?, blood_group = ?, phone = ?, phone_normalized = ?, whatsapp = ?, date_of_birth = ?, age = ?, gender = ?,
                house_name = ?, city_id = ?, address_note = ?, last_donated_date = ?, is_available = ?, notes = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                full_name,
                blood_group,
                phone,
                norm_phone,
                whatsapp,
                date_of_birth,
                age,
                gender,
                house_name,
                new_city_id,
                address_note,
                last_donated_date,
                is_available,
                notes,
                donor_id,
            ),
        )
    except DBIntegrityError:
        raise HTTPException(
            status_code=409,
            detail=f"Another donor with mobile number {phone} is already registered",
        )
    updated = conn.execute(f"{DONOR_SELECT} WHERE dn.id = ?", (donor_id,)).fetchone()
    return _donor_row_to_out(updated)


@app.patch("/api/donors/{donor_id}/availability", response_model=DonorOut)
def toggle_donor_availability(
    donor_id: int,
    payload: AvailabilityPatch,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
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
    conn: DBConnection = Depends(get_db),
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
    conn: DBConnection = Depends(get_db),
):
    _get_scoped_donor_or_404(conn, current_user, donor_id)
    conn.execute("DELETE FROM donors WHERE id = ?", (donor_id,))
    return {"message": "Donor deleted"}


# ---------------- ORGANIZATION HIERARCHY ----------------


@app.get("/api/org/hierarchy")
def get_org_hierarchy(
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role == "super_admin":
        districts = conn.execute("SELECT id, name FROM districts ORDER BY name").fetchall()
        mandalams = conn.execute("SELECT id, name, district_id FROM mandalams ORDER BY name").fetchall()
        panchayats = conn.execute(
            "SELECT id, name, unit_type, mandalam_id FROM panchayats ORDER BY name"
        ).fetchall()
        cities = conn.execute(
            """
            SELECT c.id, c.name, c.panchayat_id, COUNT(dn.id) AS donor_count
            FROM cities c
            LEFT JOIN donors dn ON dn.city_id = c.id
            GROUP BY c.id, c.name, c.panchayat_id
            ORDER BY c.name
            """
        ).fetchall()
        district = districts[0] if districts else None
    elif current_user.role == "district_admin":
        districts = conn.execute(
            "SELECT id, name FROM districts WHERE id = ?", (current_user.scope.district_id,)
        ).fetchall()
        district = districts[0] if districts else None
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
            GROUP BY c.id, c.name, c.panchayat_id
            ORDER BY c.name
            """,
            (current_user.scope.district_id,),
        ).fetchall()
    elif current_user.role == "mandalam_coord":
        districts = conn.execute(
            "SELECT id, name FROM districts WHERE id = ?", (current_user.scope.district_id,)
        ).fetchall()
        district = districts[0] if districts else None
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
            GROUP BY c.id, c.name, c.panchayat_id
            ORDER BY c.name
            """,
            (current_user.scope.mandalam_id,),
        ).fetchall()
    elif current_user.role == "panchayat_coord":
        districts = conn.execute(
            "SELECT id, name FROM districts WHERE id = ?", (current_user.scope.district_id,)
        ).fetchall()
        district = districts[0] if districts else None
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
            GROUP BY c.id, c.name, c.panchayat_id
            ORDER BY c.name
            """,
            (current_user.scope.panchayat_id,),
        ).fetchall()
    else:  # city_coord
        districts = conn.execute(
            "SELECT id, name FROM districts WHERE id = ?", (current_user.scope.district_id,)
        ).fetchall()
        district = districts[0] if districts else None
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
            GROUP BY c.id, c.name, c.panchayat_id
            """,
            (current_user.scope.city_id,),
        ).fetchall()

    return {
        "district": dict(district) if district else None,
        "districts": [dict(r) for r in districts],
        "mandalams": [dict(r) for r in mandalams],
        "panchayats": [dict(r) for r in panchayats],
        "cities": [dict(r) for r in cities],
    }


@app.post("/api/org/districts", status_code=status.HTTP_201_CREATED)
def create_district(
    payload: CreateDistrictRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role != "super_admin":
        raise HTTPException(403, "Only Super Admin can create Districts")
    try:
        cur = conn.execute(
            "INSERT INTO districts (name) VALUES (?)",
            (payload.name.strip(),),
        )
    except DBIntegrityError:
        raise HTTPException(409, "A District with that name already exists")
    row = conn.execute("SELECT id, name FROM districts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


@app.post("/api/org/mandalams", status_code=status.HTTP_201_CREATED)
def create_mandalam(
    payload: CreateMandalamRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role not in ("super_admin", "district_admin"):
        raise HTTPException(403, "Only Super Admin or District Admins can create Mandalams")

    if current_user.role == "super_admin":
        if not payload.district_id:
            raise HTTPException(400, "district_id is required")
        d_row = conn.execute("SELECT id FROM districts WHERE id = ?", (payload.district_id,)).fetchone()
        if not d_row:
            raise HTTPException(404, "District not found")
        target_district_id = payload.district_id
    else:
        if payload.district_id and payload.district_id != current_user.scope.district_id:
            raise HTTPException(403, "Cannot create Mandalam outside your District")
        target_district_id = current_user.scope.district_id

    try:
        cur = conn.execute(
            "INSERT INTO mandalams (name, district_id) VALUES (?, ?)",
            (payload.name.strip(), target_district_id),
        )
    except DBIntegrityError:
        raise HTTPException(409, "A Mandalam with that name already exists in this District")
    row = conn.execute("SELECT id, name, district_id FROM mandalams WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


@app.post("/api/org/panchayats", status_code=status.HTTP_201_CREATED)
def create_panchayat(
    payload: CreatePanchayatRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role not in ("super_admin", "district_admin", "mandalam_coord"):
        raise HTTPException(403, "Only Super Admin, District Admins, or Mandalam Coordinators can create Panchayats")
    if current_user.role == "mandalam_coord" and payload.mandalam_id != current_user.scope.mandalam_id:
        raise HTTPException(403, "Cannot create Panchayat outside your assigned Mandalam")

    if current_user.role == "super_admin":
        m_row = conn.execute("SELECT id FROM mandalams WHERE id = ?", (payload.mandalam_id,)).fetchone()
    else:
        m_row = conn.execute(
            "SELECT id FROM mandalams WHERE id = ? AND district_id = ?",
            (payload.mandalam_id, current_user.scope.district_id),
        ).fetchone()
    if not m_row:
        raise HTTPException(404, "Mandalam not found in your scope")

    try:
        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            (payload.name.strip(), payload.unit_type, payload.mandalam_id),
        )
    except DBIntegrityError:
        raise HTTPException(409, "A Panchayat/Municipality with that name already exists in this Mandalam")
    row = conn.execute(
        "SELECT id, name, unit_type, mandalam_id FROM panchayats WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return dict(row)


@app.post("/api/org/cities", status_code=status.HTTP_201_CREATED)
def create_city(
    payload: CreateCityRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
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
    if not p_row:
        raise HTTPException(404, "Panchayat not found")
    if current_user.role != "super_admin" and p_row["district_id"] != current_user.scope.district_id:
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
    except DBIntegrityError:
        raise HTTPException(409, "A City/Area with that name already exists in this Panchayat")
    row = conn.execute(
        "SELECT id, name, panchayat_id, 0 AS donor_count FROM cities WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return dict(row)


@app.delete("/api/org/districts/{district_id}")
def delete_district(
    district_id: int,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role != "super_admin":
        raise HTTPException(403, "Only Super Admin can delete Districts")
    row = conn.execute("SELECT id, name FROM districts WHERE id = ?", (district_id,)).fetchone()
    if not row:
        raise HTTPException(404, "District not found")
    conn.execute("DELETE FROM districts WHERE id = ?", (district_id,))
    return {"message": f"District '{row['name']}' deleted"}


@app.delete("/api/org/mandalams/{mandalam_id}")
def delete_mandalam(
    mandalam_id: int,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role not in ("super_admin", "district_admin"):
        raise HTTPException(403, "Only Super Admin or District Admins can delete Mandalams")
    row = conn.execute(
        "SELECT id, name, district_id FROM mandalams WHERE id = ?", (mandalam_id,)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Mandalam not found")
    if current_user.role != "super_admin" and row["district_id"] != current_user.scope.district_id:
        raise HTTPException(403, "Cannot delete Mandalam outside your District")
    conn.execute("DELETE FROM mandalams WHERE id = ?", (mandalam_id,))
    return {"message": f"Mandalam '{row['name']}' deleted"}


@app.delete("/api/org/panchayats/{panchayat_id}")
def delete_panchayat(
    panchayat_id: int,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role not in ("super_admin", "district_admin", "mandalam_coord"):
        raise HTTPException(403, "Only Super Admin, District Admins, or Mandalam Coordinators can delete Panchayats")
    row = conn.execute(
        """
        SELECT p.id, p.name, p.mandalam_id, m.district_id
        FROM panchayats p
        JOIN mandalams m ON m.id = p.mandalam_id
        WHERE p.id = ?
        """,
        (panchayat_id,),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Panchayat not found")
    if current_user.role != "super_admin" and row["district_id"] != current_user.scope.district_id:
        raise HTTPException(403, "Cannot delete Panchayat outside your District")
    if current_user.role == "mandalam_coord" and row["mandalam_id"] != current_user.scope.mandalam_id:
        raise HTTPException(403, "Cannot delete Panchayat outside your assigned Mandalam")
    conn.execute("DELETE FROM panchayats WHERE id = ?", (panchayat_id,))
    return {"message": f"Panchayat '{row['name']}' deleted"}


@app.delete("/api/org/cities/{city_id}")
def delete_city(
    city_id: int,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "Area coordinators cannot delete Areas")
    row = conn.execute(
        """
        SELECT c.id, c.name, c.panchayat_id, p.mandalam_id, m.district_id
        FROM cities c
        JOIN panchayats p ON p.id = c.panchayat_id
        JOIN mandalams m ON m.id = p.mandalam_id
        WHERE c.id = ?
        """,
        (city_id,),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Area not found")
    if current_user.role != "super_admin" and row["district_id"] != current_user.scope.district_id:
        raise HTTPException(403, "Cannot delete Area outside your District")
    if current_user.role == "mandalam_coord" and row["mandalam_id"] != current_user.scope.mandalam_id:
        raise HTTPException(403, "Cannot delete Area outside your assigned Mandalam")
    if current_user.role == "panchayat_coord" and row["panchayat_id"] != current_user.scope.panchayat_id:
        raise HTTPException(403, "Cannot delete Area outside your assigned Panchayat")
    conn.execute("DELETE FROM cities WHERE id = ?", (city_id,))
    return {"message": f"Area '{row['name']}' deleted"}


# ---------------- USER & COORDINATOR MANAGEMENT ----------------


def _resolve_target_user_scope(
    conn: DBConnection,
    current_user: UserOut,
    role: str,
    district_id: Optional[int],
    mandalam_id: Optional[int],
    panchayat_id: Optional[int],
    city_id: Optional[int],
):
    if ROLE_RANK[role] >= ROLE_RANK[current_user.role]:
        raise HTTPException(403, "You can only assign roles strictly below your own tier")

    resolved_district_id = current_user.scope.district_id
    resolved_mandalam_id = None
    resolved_panchayat_id = None
    resolved_city_id = None

    if role == "district_admin":
        target_d = district_id if current_user.role == "super_admin" else current_user.scope.district_id
        if not target_d:
            raise HTTPException(400, "district_id is required for a District Admin")
        d = conn.execute("SELECT id FROM districts WHERE id = ?", (target_d,)).fetchone()
        if not d:
            raise HTTPException(404, "District not found")
        resolved_district_id = d["id"]

    elif role == "mandalam_coord":
        if not mandalam_id:
            raise HTTPException(400, "mandalam_id is required for a Mandalam Coordinator")
        if current_user.role == "super_admin":
            m = conn.execute("SELECT id, district_id FROM mandalams WHERE id = ?", (mandalam_id,)).fetchone()
        else:
            m = conn.execute(
                "SELECT id, district_id FROM mandalams WHERE id = ? AND district_id = ?",
                (mandalam_id, current_user.scope.district_id),
            ).fetchone()
        if not m:
            raise HTTPException(404, "Mandalam not found in your scope")
        resolved_district_id = m["district_id"]
        resolved_mandalam_id = m["id"]

    elif role == "panchayat_coord":
        if not panchayat_id:
            raise HTTPException(400, "panchayat_id is required for a Panchayat Coordinator")
        p = conn.execute(
            """
            SELECT p.id, p.mandalam_id, m.district_id
            FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE p.id = ?
            """,
            (panchayat_id,),
        ).fetchone()
        if not p:
            raise HTTPException(404, "Panchayat not found")
        if current_user.role != "super_admin" and p["district_id"] != current_user.scope.district_id:
            raise HTTPException(403, "Panchayat is outside your District")
        if current_user.role == "mandalam_coord" and p["mandalam_id"] != current_user.scope.mandalam_id:
            raise HTTPException(403, "Cannot assign user outside your Mandalam")
        resolved_district_id = p["district_id"]
        resolved_mandalam_id = p["mandalam_id"]
        resolved_panchayat_id = p["id"]

    elif role == "city_coord":
        if not city_id:
            raise HTTPException(400, "city_id is required for a City/Area Coordinator")
        city_info = verify_city_in_scope(conn, current_user, city_id)
        resolved_district_id = city_info["district_id"]
        resolved_mandalam_id = city_info["mandalam_id"]
        resolved_panchayat_id = city_info["panchayat_id"]
        resolved_city_id = city_info["city_id"]

    return resolved_district_id, resolved_mandalam_id, resolved_panchayat_id, resolved_city_id


def _verify_target_user_manageable(
    conn: DBConnection, current_user: UserOut, user_id: int
) -> DBRow:
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot manage user accounts")

    target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not target:
        raise HTTPException(404, "User not found")
    if ROLE_RANK[target["role"]] >= ROLE_RANK[current_user.role]:
        raise HTTPException(403, "Cannot modify a user at or above your tier")
    if current_user.role != "super_admin" and target["district_id"] != current_user.scope.district_id:
        raise HTTPException(403, "Access denied: outside your District")
    if current_user.role == "mandalam_coord" and target["mandalam_id"] != current_user.scope.mandalam_id:
        raise HTTPException(403, "Access denied: outside your Mandalam")
    if current_user.role == "panchayat_coord" and target["panchayat_id"] != current_user.scope.panchayat_id:
        raise HTTPException(403, "Access denied: outside your Panchayat")
    return target


@app.get("/api/users", response_model=List[UserOut])
@app.get("/api/coordinators", response_model=List[UserOut])
def list_users(
    q: Optional[str] = Query(default=None, max_length=100),
    role: Optional[str] = None,
    district_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot manage user accounts")

    clauses = []
    params: list = []

    if current_user.role == "super_admin":
        clauses.append("role != 'super_admin'")
        if district_id is not None:
            clauses.append("district_id = ?")
            params.append(district_id)
    elif current_user.role == "district_admin":
        clauses.append("district_id = ? AND role IN ('mandalam_coord', 'panchayat_coord', 'city_coord')")
        params.append(current_user.scope.district_id)
    elif current_user.role == "mandalam_coord":
        clauses.append("mandalam_id = ? AND role IN ('panchayat_coord', 'city_coord')")
        params.append(current_user.scope.mandalam_id)
    else:  # panchayat_coord
        clauses.append("panchayat_id = ? AND role = 'city_coord'")
        params.append(current_user.scope.panchayat_id)

    if role:
        clauses.append("role = ?")
        params.append(role)
    if is_active is not None:
        clauses.append("is_active = ?")
        params.append(1 if is_active else 0)
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(full_name LIKE ? OR username LIKE ? OR phone LIKE ?)")
        params.extend([like, like, like])

    where_sql = " AND ".join(clauses) if clauses else "1=1"
    rows = conn.execute(
        f"SELECT * FROM users WHERE {where_sql} ORDER BY created_at DESC, id DESC",
        params,
    ).fetchall()
    return [row_to_user_out(conn, r) for r in rows]


@app.post("/api/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
@app.post("/api/coordinators", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateCoordinatorRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    if current_user.role == "city_coord":
        raise HTTPException(403, "City coordinators cannot create user accounts")

    district_id, mandalam_id, panchayat_id, city_id = _resolve_target_user_scope(
        conn,
        current_user,
        payload.role,
        payload.district_id,
        payload.mandalam_id,
        payload.panchayat_id,
        payload.city_id,
    )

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
    except DBIntegrityError:
        raise HTTPException(409, "Username already exists")

    row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_user_out(conn, row)


@app.put("/api/users/{user_id}", response_model=UserOut)
@app.put("/api/coordinators/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    existing = _verify_target_user_manageable(conn, current_user, user_id)
    data = payload.model_dump(exclude_unset=True)

    new_role = data.get("role", existing["role"])
    scope_changed = any(
        k in data for k in ("role", "district_id", "mandalam_id", "panchayat_id", "city_id")
    )
    if scope_changed:
        district_id, mandalam_id, panchayat_id, city_id = _resolve_target_user_scope(
            conn,
            current_user,
            new_role,
            data.get("district_id", existing["district_id"]),
            data.get("mandalam_id", existing["mandalam_id"]),
            data.get("panchayat_id", existing["panchayat_id"]),
            data.get("city_id", existing["city_id"]),
        )
    else:
        district_id = existing["district_id"]
        mandalam_id = existing["mandalam_id"]
        panchayat_id = existing["panchayat_id"]
        city_id = existing["city_id"]

    username = data.get("username", existing["username"]).strip().lower()
    full_name = data.get("full_name", existing["full_name"]).strip()
    phone = data.get("phone", existing["phone"]).strip()
    is_active = int(data["is_active"]) if "is_active" in data else existing["is_active"]
    password_hash = (
        hash_password(data["password"])
        if data.get("password")
        else existing["password_hash"]
    )

    try:
        conn.execute(
            """
            UPDATE users SET
                username = ?, full_name = ?, phone = ?, password_hash = ?, role = ?,
                district_id = ?, mandalam_id = ?, panchayat_id = ?, city_id = ?, is_active = ?
            WHERE id = ?
            """,
            (
                username,
                full_name,
                phone,
                password_hash,
                new_role,
                district_id,
                mandalam_id,
                panchayat_id,
                city_id,
                is_active,
                user_id,
            ),
        )
    except DBIntegrityError:
        raise HTTPException(409, "Username already exists")

    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return row_to_user_out(conn, updated)


@app.patch("/api/users/{user_id}/status", response_model=UserOut)
@app.patch("/api/coordinators/{user_id}/status", response_model=UserOut)
def update_user_status(
    user_id: int,
    payload: CoordinatorStatusPatch,
    current_user: UserOut = Depends(get_current_user),
    conn: DBConnection = Depends(get_db),
):
    _verify_target_user_manageable(conn, current_user, user_id)
    conn.execute(
        "UPDATE users SET is_active = ? WHERE id = ?",
        (1 if payload.is_active else 0, user_id),
    )
    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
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

