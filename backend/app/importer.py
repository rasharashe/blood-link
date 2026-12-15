import csv
import io
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .auth import verify_city_in_scope
from .database import DBConnection, DBIntegrityError, DBRow
from .schemas import BLOOD_GROUPS, UserOut, compute_age, normalize_full_name, normalize_phone

MAX_IMPORT_ROWS = 5000

TEMPLATE_COLUMNS = [
    "full_name",
    "blood_group",
    "phone",
    "date_of_birth",
    "gender",
    "house_name",
    "area",
    "panchayat",
    "whatsapp",
    "address_note",
    "last_donated_date",
    "is_available",
    "notes",
]

HEADER_ALIASES = {
    "full_name": "full_name",
    "name": "full_name",
    "donor_name": "full_name",
    "donor": "full_name",
    "blood_group": "blood_group",
    "blood": "blood_group",
    "group": "blood_group",
    "bg": "blood_group",
    "phone": "phone",
    "mobile": "phone",
    "mobile_number": "phone",
    "phone_number": "phone",
    "contact": "phone",
    "contact_number": "phone",
    "date_of_birth": "date_of_birth",
    "dob": "date_of_birth",
    "birth_date": "date_of_birth",
    "birthdate": "date_of_birth",
    "birthday": "date_of_birth",
    "age": "age",
    "gender": "gender",
    "sex": "gender",
    "house_name": "house_name",
    "house": "house_name",
    "home_name": "house_name",
    "house_no": "house_name",
    "city": "city",
    "city_name": "city",
    "area": "city",
    "city_area": "city",
    "city/area": "city",
    "panchayat": "panchayat",
    "panchayat_name": "panchayat",
    "municipality": "panchayat",
    "whatsapp": "whatsapp",
    "whatsapp_number": "whatsapp",
    "wa": "whatsapp",
    "address_note": "address_note",
    "address": "address_note",
    "landmark": "address_note",
    "ward": "address_note",
    "last_donated_date": "last_donated_date",
    "last_donated": "last_donated_date",
    "donated_date": "last_donated_date",
    "is_available": "is_available",
    "available": "is_available",
    "status": "is_available",
    "notes": "notes",
    "note": "notes",
    "remarks": "notes",
}


def _normalize_header(raw: object) -> str:
    if raw is None:
        return ""
    cleaned = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return HEADER_ALIASES.get(cleaned, cleaned)


def _cell_to_str(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    if isinstance(val, (datetime, date)):
        return val.date().isoformat() if isinstance(val, datetime) else val.isoformat()
    return str(val).strip()


def _parse_date_value(val: object) -> Optional[str]:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        parsed = val.date()
    elif isinstance(val, date):
        parsed = val
    else:
        s = str(val).strip()
        if not s:
            return None
        parsed = None
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                parsed = datetime.strptime(s, fmt).date()
                break
            except ValueError:
                continue
        if parsed is None:
            raise ValueError(f"Invalid date '{s}' (use YYYY-MM-DD)")
    if parsed > date.today():
        raise ValueError("Date cannot be in the future")
    return parsed.isoformat()


def _parse_bool_value(val: object) -> bool:
    s = _cell_to_str(val).lower()
    if not s:
        return True
    if s in ("1", "true", "yes", "y", "available", "active"):
        return True
    if s in ("0", "false", "no", "n", "unavailable", "inactive"):
        return False
    raise ValueError(f"Invalid availability value '{s}' (use Yes or No)")


def _parse_gender(val: object, required: bool = False) -> str:
    s = _cell_to_str(val).lower()
    if not s:
        if required:
            raise ValueError("Missing 'gender' (use Male, Female, or Other)")
        return "Male"
    if s in ("m", "male"):
        return "Male"
    if s in ("f", "female"):
        return "Female"
    if s in ("o", "other"):
        return "Other"
    raise ValueError(f"Invalid gender '{s}' (use Male, Female, or Other)")


def _get_scoped_cities(conn: DBConnection, user: UserOut) -> List[DBRow]:
    if user.role == "super_admin":
        return conn.execute(
            """
            SELECT c.id AS city_id, c.name AS city_name,
                   p.id AS panchayat_id, p.name AS panchayat_name,
                   m.name AS mandalam_name, d.name AS district_name
            FROM cities c
            JOIN panchayats p ON p.id = c.panchayat_id
            JOIN mandalams m ON m.id = p.mandalam_id
            JOIN districts d ON d.id = m.district_id
            ORDER BY d.name, m.name, p.name, c.name
            """
        ).fetchall()
    if user.role == "city_coord":
        return conn.execute(
            """
            SELECT c.id AS city_id, c.name AS city_name,
                   p.id AS panchayat_id, p.name AS panchayat_name,
                   m.name AS mandalam_name
            FROM cities c
            JOIN panchayats p ON p.id = c.panchayat_id
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE c.id = ?
            """,
            (user.scope.city_id,),
        ).fetchall()
    if user.role == "panchayat_coord":
        return conn.execute(
            """
            SELECT c.id AS city_id, c.name AS city_name,
                   p.id AS panchayat_id, p.name AS panchayat_name,
                   m.name AS mandalam_name
            FROM cities c
            JOIN panchayats p ON p.id = c.panchayat_id
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE p.id = ?
            ORDER BY c.name
            """,
            (user.scope.panchayat_id,),
        ).fetchall()
    if user.role == "mandalam_coord":
        return conn.execute(
            """
            SELECT c.id AS city_id, c.name AS city_name,
                   p.id AS panchayat_id, p.name AS panchayat_name,
                   m.name AS mandalam_name
            FROM cities c
            JOIN panchayats p ON p.id = c.panchayat_id
            JOIN mandalams m ON m.id = p.mandalam_id
            WHERE m.id = ?
            ORDER BY p.name, c.name
            """,
            (user.scope.mandalam_id,),
        ).fetchall()
    return conn.execute(
        """
        SELECT c.id AS city_id, c.name AS city_name,
               p.id AS panchayat_id, p.name AS panchayat_name,
               m.name AS mandalam_name
        FROM cities c
        JOIN panchayats p ON p.id = c.panchayat_id
        JOIN mandalams m ON m.id = p.mandalam_id
        WHERE m.district_id = ?
        ORDER BY m.name, p.name, c.name
        """,
        (user.scope.district_id,),
    ).fetchall()


def _get_scoped_panchayats(conn: DBConnection, user: UserOut) -> List[DBRow]:
    if user.role == "super_admin":
        return conn.execute(
            """
            SELECT p.id AS panchayat_id, p.name AS panchayat_name,
                   m.id AS mandalam_id, m.name AS mandalam_name,
                   d.id AS district_id, d.name AS district_name
            FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            JOIN districts d ON d.id = m.district_id
            ORDER BY d.name, m.name, p.name
            """
        ).fetchall()
    if user.role == "city_coord":
        return []
    if user.role == "panchayat_coord":
        return conn.execute(
            """
            SELECT p.id AS panchayat_id, p.name AS panchayat_name,
                   m.id AS mandalam_id, m.name AS mandalam_name,
                   d.id AS district_id, d.name AS district_name
            FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            JOIN districts d ON d.id = m.district_id
            WHERE p.id = ?
            """,
            (user.scope.panchayat_id,),
        ).fetchall()
    if user.role == "mandalam_coord":
        return conn.execute(
            """
            SELECT p.id AS panchayat_id, p.name AS panchayat_name,
                   m.id AS mandalam_id, m.name AS mandalam_name,
                   d.id AS district_id, d.name AS district_name
            FROM panchayats p
            JOIN mandalams m ON m.id = p.mandalam_id
            JOIN districts d ON d.id = m.district_id
            WHERE p.mandalam_id = ?
            ORDER BY p.name
            """,
            (user.scope.mandalam_id,),
        ).fetchall()
    return conn.execute(
        """
        SELECT p.id AS panchayat_id, p.name AS panchayat_name,
               m.id AS mandalam_id, m.name AS mandalam_name,
               d.id AS district_id, d.name AS district_name
        FROM panchayats p
        JOIN mandalams m ON m.id = p.mandalam_id
        JOIN districts d ON d.id = m.district_id
        WHERE m.district_id = ?
        ORDER BY m.name, p.name
        """,
        (user.scope.district_id,),
    ).fetchall()


def _sample_rows_for_user(scoped_cities: List[DBRow]) -> List[List[object]]:
    c1 = scoped_cities[0] if scoped_cities else None
    c2 = scoped_cities[1] if len(scoped_cities) > 1 else c1
    city1 = c1["city_name"] if c1 else "Tirur Town"
    panch1 = c1["panchayat_name"] if c1 else "Tirur Municipality"
    city2 = c2["city_name"] if c2 else city1
    panch2 = c2["panchayat_name"] if c2 else panch1

    return [
        ["Arjun Menon", "O+", "9847123456", "2000-05-14", "Male", "Green Villa", city1, panch1, "9847123456", "Near Bus Stand", "", "Yes", "Available evenings"],
        ["Fathima N", "A+", "9847123457", "2002-09-21", "Female", "Darul Aman", city2, panch2, "", "Main Road", "2025-08-15", "Yes", ""],
        ["Rahul Krishnan", "B-", "9847123458", "1994-03-08", "Male", "Sree Nilayam", city1, panch1, "9847123458", "Ward 5", "", "No", "Travelling this week"],
    ]


def generate_sample_csv(conn: DBConnection, user: UserOut) -> bytes:
    scoped_cities = _get_scoped_cities(conn, user)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(TEMPLATE_COLUMNS)
    for row in _sample_rows_for_user(scoped_cities):
        writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")


def generate_sample_xlsx(conn: DBConnection, user: UserOut) -> bytes:
    scoped_cities = _get_scoped_cities(conn, user)
    wb = Workbook()
    ws = wb.active
    ws.title = "Donors"

    header_fill = PatternFill(start_color="B91C1C", end_color="B91C1C", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    ws.append(TEMPLATE_COLUMNS)
    for col_idx in range(1, len(TEMPLATE_COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in _sample_rows_for_user(scoped_cities):
        ws.append(row)

    widths = [20, 14, 15, 15, 10, 20, 20, 22, 15, 22, 18, 13, 24]
    for idx, w in enumerate(widths, start=1):
        col_letter = ws.cell(row=1, column=idx).column_letter
        ws.column_dimensions[col_letter].width = w

    # Sheet 2: Instructions & Valid Areas in Scope
    ws2 = wb.create_sheet("Instructions & Areas")
    ws2.append(["Column Name", "Required?", "Accepted Values / Notes"])
    for col_idx in range(1, 4):
        cell = ws2.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    instructions = [
        ["full_name", "Required", "Donor's full name (min 2 chars)"],
        ["blood_group", "Required", "One of: A+, A-, B+, B-, AB+, AB-, O+, O-"],
        ["phone", "Required", "Phone number (7-20 digits)"],
        ["date_of_birth", "Required", "YYYY-MM-DD or DD-MM-YYYY (donor age up to 100; under-18 allowed; fallback: age column)"],
        ["gender", "Required", "Male, Female, or Other"],
        ["house_name", "Required", "Donor's House Name"],
        ["area", "Required (or Default Area)", "Exact Area name from your scope (see list below; 'city' header also accepted)"],
        ["panchayat", "Optional", "Helpful if two Panchayats share the same Area name"],
        ["whatsapp", "Optional", "Defaults to phone number if left blank"],
        ["address_note", "Optional", "Ward number or nearby landmark"],
        ["last_donated_date", "Optional", "YYYY-MM-DD or DD-MM-YYYY (must not be a future date)"],
        ["is_available", "Optional", "Yes / No (defaults to Yes)"],
        ["notes", "Optional", "Any coordinator notes"],
    ]
    for item in instructions:
        ws2.append(item)

    ws2.append([])
    ws2.append(["Valid Areas in Your Scope", "Panchayat / Municipality", "Mandalam"])
    row_num = ws2.max_row
    for col_idx in range(1, 4):
        cell = ws2.cell(row=row_num, column=col_idx)
        cell.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        cell.font = Font(color="FFFFFF", bold=True)

    for c in scoped_cities:
        ws2.append([c["city_name"], c["panchayat_name"], c["mandalam_name"]])

    ws2.column_dimensions["A"].width = 28
    ws2.column_dimensions["B"].width = 28
    ws2.column_dimensions["C"].width = 48

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _read_rows_from_file(filename: str, content: bytes) -> List[Tuple[int, Dict[str, object]]]:
    lower = filename.lower()
    if lower.endswith(".csv"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        reader = csv.reader(io.StringIO(text))
        all_rows = list(reader)
        if not all_rows:
            return []
        headers = [_normalize_header(h) for h in all_rows[0]]
        result: List[Tuple[int, Dict[str, object]]] = []
        for idx, raw_row in enumerate(all_rows[1:], start=2):
            if not any(str(c).strip() for c in raw_row):
                continue
            row_dict = {
                headers[i]: raw_row[i] if i < len(raw_row) else ""
                for i in range(len(headers))
                if headers[i]
            }
            result.append((idx, row_dict))
        return result

    if lower.endswith(".xlsx") or lower.endswith(".xlsm"):
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            header_row = next(rows_iter)
        except StopIteration:
            wb.close()
            return []
        headers = [_normalize_header(h) for h in header_row]
        result = []
        for idx, raw_row in enumerate(rows_iter, start=2):
            if not any(v is not None and str(v).strip() != "" for v in raw_row):
                continue
            row_dict = {
                headers[i]: raw_row[i] if i < len(raw_row) else None
                for i in range(len(headers))
                if headers[i]
            }
            result.append((idx, row_dict))
        wb.close()
        return result

    raise HTTPException(
        status_code=400,
        detail="Unsupported file format. Please upload a .xlsx or .csv file.",
    )


def import_donors_from_file(
    conn: DBConnection,
    user: UserOut,
    filename: str,
    content: bytes,
    default_city_id: Optional[int] = None,
    create_missing_areas: bool = False,
    default_panchayat_id: Optional[int] = None,
) -> dict:
    if default_city_id is not None:
        verify_city_in_scope(conn, user, default_city_id)
    elif user.role == "city_coord":
        default_city_id = user.scope.city_id

    if create_missing_areas and user.role == "city_coord":
        raise HTTPException(
            status_code=403,
            detail="Area coordinators do not have permission to create new Areas.",
        )

    scoped_panchayats = _get_scoped_panchayats(conn, user) if create_missing_areas else []
    panchayat_by_id: Dict[int, DBRow] = {
        p["panchayat_id"]: p for p in scoped_panchayats
    }
    panchayats_by_name: Dict[str, List[DBRow]] = {}
    for p in scoped_panchayats:
        panchayats_by_name.setdefault(p["panchayat_name"].strip().lower(), []).append(p)

    if create_missing_areas:
        if default_panchayat_id is not None:
            if default_panchayat_id not in panchayat_by_id:
                raise HTTPException(
                    status_code=403,
                    detail="Selected Parent Panchayat was not found in your allowed scope.",
                )
        elif user.role == "panchayat_coord":
            default_panchayat_id = user.scope.panchayat_id
        elif len(scoped_panchayats) == 1:
            default_panchayat_id = scoped_panchayats[0]["panchayat_id"]

    rows = _read_rows_from_file(filename, content)
    if not rows:
        raise HTTPException(status_code=400, detail="The uploaded file contains no donor rows.")
    if len(rows) > MAX_IMPORT_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"File has {len(rows)} rows. Maximum allowed per upload is {MAX_IMPORT_ROWS}.",
        )

    scoped_cities = _get_scoped_cities(conn, user)
    scoped_city_ids = {c["city_id"] for c in scoped_cities}
    by_city_name: Dict[str, List[DBRow]] = {}
    by_city_and_panchayat: Dict[Tuple[str, str], DBRow] = {}
    by_city_and_panchayat_id: Dict[Tuple[str, int], DBRow] = {}
    for c in scoped_cities:
        cname = c["city_name"].strip().lower()
        pname = c["panchayat_name"].strip().lower()
        by_city_name.setdefault(cname, []).append(c)
        by_city_and_panchayat[(cname, pname)] = c
        by_city_and_panchayat_id[(cname, c["panchayat_id"])] = c

    existing_by_phone: Dict[str, DBRow] = {
        normalize_phone(r["phone"]): r
        for r in conn.execute("SELECT * FROM donors").fetchall()
    }
    seen_in_file = set()

    to_insert: List[tuple] = []
    to_update: List[tuple] = []
    created_areas: List[str] = []
    errors: List[dict] = []

    def _get_or_create_area(city_name: str, panchayat_name: str) -> int:
        if panchayat_name:
            p_matches = panchayats_by_name.get(panchayat_name.strip().lower(), [])
            if not p_matches:
                raise ValueError(
                    f"Panchayat '{panchayat_name}' not found in your allowed scope"
                )
            if len(p_matches) > 1:
                chosen = next(
                    (p for p in p_matches if p["panchayat_id"] == default_panchayat_id),
                    None,
                )
                if chosen is None:
                    raise ValueError(
                        f"Panchayat '{panchayat_name}' exists in multiple Mandalams; select a Parent Panchayat above"
                    )
                target_p = chosen
            else:
                target_p = p_matches[0]
        else:
            if default_panchayat_id is None or default_panchayat_id not in panchayat_by_id:
                raise ValueError(
                    f"Area '{city_name}' not found; select a Parent Panchayat above to auto-create it"
                )
            target_p = panchayat_by_id[default_panchayat_id]

        clean_area = city_name.strip()[:100]
        cname_l = clean_area.lower()
        target_p_id = target_p["panchayat_id"]

        existing_area = by_city_and_panchayat_id.get((cname_l, target_p_id))
        if existing_area is not None:
            return existing_area["city_id"]

        try:
            cur = conn.execute(
                "INSERT INTO cities (name, panchayat_id) VALUES (?, ?)",
                (clean_area, target_p_id),
            )
            new_city_id = cur.lastrowid
        except DBIntegrityError:
            found = conn.execute(
                "SELECT id FROM cities WHERE lower(name) = ? AND panchayat_id = ?",
                (cname_l, target_p_id),
            ).fetchone()
            if not found:
                raise ValueError(f"Could not create Area '{clean_area}'")
            new_city_id = found["id"]

        area_row = {
            "city_id": new_city_id,
            "city_name": clean_area,
            "panchayat_id": target_p_id,
            "panchayat_name": target_p["panchayat_name"],
            "mandalam_name": target_p["mandalam_name"],
            "district_name": target_p["district_name"],
        }
        scoped_city_ids.add(new_city_id)
        by_city_name.setdefault(cname_l, []).append(area_row)
        by_city_and_panchayat[(cname_l, target_p["panchayat_name"].strip().lower())] = area_row
        by_city_and_panchayat_id[(cname_l, target_p_id)] = area_row
        created_areas.append(f"{clean_area} ({target_p['panchayat_name']})")
        return new_city_id

    def _resolve_target_city(
        city_name: str,
        panchayat_name: str,
        fallback_city_id: Optional[int],
        allow_create: bool = False,
    ) -> Optional[int]:
        if city_name:
            cname_l = city_name.lower()
            if user.role == "city_coord":
                expected = (user.scope.city_name or "").strip().lower()
                if cname_l != expected:
                    raise ValueError(
                        f"Area coordinators can only import donors into '{user.scope.city_name}'"
                    )
                return user.scope.city_id
            if panchayat_name:
                match = by_city_and_panchayat.get((cname_l, panchayat_name.lower()))
                if match:
                    return match["city_id"]
                if allow_create:
                    return _get_or_create_area(city_name, panchayat_name)
                raise ValueError(
                    f"Area '{city_name}' under '{panchayat_name}' not found in your scope"
                )
            matches = by_city_name.get(cname_l, [])
            if not matches:
                if allow_create:
                    return _get_or_create_area(city_name, "")
                raise ValueError(f"Area '{city_name}' not found in your allowed scope")
            if len(matches) > 1:
                if default_panchayat_id is not None:
                    preferred = by_city_and_panchayat_id.get((cname_l, default_panchayat_id))
                    if preferred is not None:
                        return preferred["city_id"]
                raise ValueError(
                    f"Area '{city_name}' exists in multiple Panchayats; add 'panchayat' column"
                )
            return matches[0]["city_id"]
        if fallback_city_id is not None:
            return fallback_city_id
        return None

    for row_num, data in rows:
        try:
            phone = _cell_to_str(data.get("phone"))
            norm_phone = normalize_phone(phone)
            if len(phone) < 7 or len(phone) > 20 or len(norm_phone) < 7:
                raise ValueError(f"Invalid phone '{phone or '(empty)'}'")
            if norm_phone in seen_in_file:
                raise ValueError(f"Duplicate mobile number '{phone}' (repeated in this file)")

            existing = existing_by_phone.get(norm_phone)
            raw_full_name = normalize_full_name(_cell_to_str(data.get("full_name")))
            raw_bg = _cell_to_str(data.get("blood_group")).upper().replace(" ", "")
            raw_dob = data.get("date_of_birth")
            raw_dob_str = _cell_to_str(raw_dob)
            raw_age = _cell_to_str(data.get("age"))
            raw_gender = _cell_to_str(data.get("gender"))
            raw_last_donated = data.get("last_donated_date")
            raw_last_donated_str = _cell_to_str(raw_last_donated)
            raw_available = _cell_to_str(data.get("is_available"))
            city_name = _cell_to_str(data.get("city"))
            panchayat_name = _cell_to_str(data.get("panchayat"))
            raw_whatsapp = _cell_to_str(data.get("whatsapp"))
            raw_house_name = _cell_to_str(data.get("house_name"))[:150]
            raw_address_note = _cell_to_str(data.get("address_note"))[:200]
            raw_notes = _cell_to_str(data.get("notes"))[:300]

            if existing is not None:
                if existing["city_id"] not in scoped_city_ids:
                    raise ValueError(
                        f"Mobile number '{phone}' belongs to a donor outside your allowed scope"
                    )

                full_name = raw_full_name if raw_full_name else existing["full_name"]
                if len(full_name) < 2:
                    raise ValueError("Missing or too-short 'full_name'")

                blood_group = raw_bg if raw_bg else existing["blood_group"]
                if blood_group not in BLOOD_GROUPS:
                    raise ValueError(f"Invalid blood_group '{blood_group}'")

                if raw_dob_str:
                    dob_str = _parse_date_value(raw_dob)
                    age = compute_age(dob_str)
                    if age < 0 or age > 100:
                        raise ValueError(
                            f"Calculated age {age} from date_of_birth '{dob_str}' must be between 0 and 100"
                        )
                elif raw_age:
                    try:
                        age = int(float(raw_age))
                    except ValueError:
                        raise ValueError(f"Invalid age '{raw_age}'")
                    if age < 0 or age > 100:
                        raise ValueError(f"Age {age} must be between 0 and 100")
                    dob_str = f"{date.today().year - age}-01-01"
                else:
                    dob_str = existing["date_of_birth"]
                    age = compute_age(dob_str) if dob_str else int(existing["age"])

                gender = _parse_gender(raw_gender) if raw_gender else existing["gender"]
                last_donated_date = (
                    _parse_date_value(raw_last_donated)
                    if raw_last_donated_str
                    else existing["last_donated_date"]
                )
                is_available = (
                    (1 if _parse_bool_value(raw_available) else 0)
                    if raw_available
                    else int(existing["is_available"])
                )
                target_city_id = _resolve_target_city(
                    city_name,
                    panchayat_name,
                    default_city_id,
                    allow_create=create_missing_areas,
                )
                if target_city_id is None:
                    target_city_id = existing["city_id"]

                house_name = raw_house_name if raw_house_name else (existing["house_name"] or "")
                whatsapp = raw_whatsapp[:20] if raw_whatsapp else (existing["whatsapp"] or phone)[:20]
                address_note = raw_address_note if raw_address_note else (existing["address_note"] or "")
                notes = raw_notes if raw_notes else (existing["notes"] or "")

                seen_in_file.add(norm_phone)
                to_update.append(
                    (
                        full_name[:100],
                        blood_group,
                        phone,
                        norm_phone,
                        whatsapp,
                        dob_str,
                        age,
                        gender,
                        house_name,
                        target_city_id,
                        address_note,
                        last_donated_date,
                        is_available,
                        notes,
                        existing["id"],
                    )
                )
                continue

            # New donor insert path
            if len(raw_full_name) < 2:
                raise ValueError("Missing or too-short 'full_name'")
            if raw_bg not in BLOOD_GROUPS:
                raise ValueError(f"Invalid blood_group '{raw_bg or '(empty)'}'")

            if raw_dob_str:
                dob_str = _parse_date_value(raw_dob)
                age = compute_age(dob_str)
                if age < 0 or age > 100:
                    raise ValueError(
                        f"Calculated age {age} from date_of_birth '{dob_str}' must be between 0 and 100"
                    )
            else:
                if not raw_age:
                    raise ValueError("Missing 'date_of_birth' (YYYY-MM-DD)")
                try:
                    age = int(float(raw_age))
                except ValueError:
                    raise ValueError(f"Invalid age '{raw_age}'")
                if age < 0 or age > 100:
                    raise ValueError(f"Age {age} must be between 0 and 100")
                dob_str = f"{date.today().year - age}-01-01"

            gender = _parse_gender(raw_gender, required=True)
            if not raw_house_name:
                raise ValueError("Missing 'house_name'")
            last_donated_date = _parse_date_value(raw_last_donated)
            is_available = _parse_bool_value(raw_available)

            target_city_id = _resolve_target_city(
                city_name,
                panchayat_name,
                default_city_id,
                allow_create=create_missing_areas,
            )
            if target_city_id is None:
                raise ValueError("Missing 'area' (or select a Default Area before uploading)")

            whatsapp = raw_whatsapp or phone
            seen_in_file.add(norm_phone)

            to_insert.append(
                (
                    raw_full_name[:100],
                    raw_bg,
                    phone,
                    norm_phone,
                    whatsapp[:20],
                    dob_str,
                    age,
                    gender,
                    raw_house_name,
                    target_city_id,
                    raw_address_note,
                    last_donated_date,
                    1 if is_available else 0,
                    raw_notes,
                    user.id,
                )
            )
        except ValueError as exc:
            errors.append({"row": row_num, "reason": str(exc)})

    if to_update:
        conn.executemany(
            """
            UPDATE donors SET
                full_name = ?, blood_group = ?, phone = ?, phone_normalized = ?, whatsapp = ?,
                date_of_birth = ?, age = ?, gender = ?, house_name = ?, city_id = ?,
                address_note = ?, last_donated_date = ?, is_available = ?, notes = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            to_update,
        )

    if to_insert:
        conn.executemany(
            """
            INSERT INTO donors (
                full_name, blood_group, phone, phone_normalized, whatsapp, date_of_birth, age, gender,
                house_name, city_id, address_note, last_donated_date, is_available, notes, added_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            to_insert,
        )

    return {
        "total_rows": len(rows),
        "created_count": len(to_insert),
        "updated_count": len(to_update),
        "skipped_count": len(errors),
        "created_areas_count": len(created_areas),
        "created_areas": created_areas[:100],
        "errors": errors[:200],
    }
