from datetime import date
import io
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.bootstrap import bootstrap_super_admin
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_bloodlink.db"
    monkeypatch.setattr("app.config.DB_PATH", test_db)
    monkeypatch.setattr("app.database.DB_PATH", test_db)
    monkeypatch.setattr("app.auth.DB_PATH", test_db)
    monkeypatch.setattr("app.bootstrap.config.DB_PATH", test_db)
    monkeypatch.setattr("app.main.DB_PATH", test_db)
    monkeypatch.setattr("app.config.SUPER_ADMIN_USERNAME", "superadmin")
    monkeypatch.setattr("app.config.SUPER_ADMIN_PASSWORD", "SecretPass123")
    monkeypatch.setattr("app.config.SUPER_ADMIN_FULL_NAME", "Root Super Admin")
    monkeypatch.setattr("app.config.SUPER_ADMIN_PHONE", "9847000000")

    with TestClient(app) as c:
        yield c


def auth_header(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def setup_hierarchy_and_users(client: TestClient):
    sa_headers = auth_header(client, "superadmin", "SecretPass123")

    # Verify pure startup: 0 districts, 0 donors, 0 lower users
    org = client.get("/api/org/hierarchy", headers=sa_headers).json()
    assert org["districts"] == []
    assert org["cities"] == []
    assert client.get("/api/users", headers=sa_headers).json() == []
    assert client.get("/api/donors", headers=sa_headers).json() == []

    # Super Admin creates District -> Mandalam -> Panchayat -> Cities
    d_id = client.post("/api/org/districts", headers=sa_headers, json={"name": "Malappuram"}).json()["id"]
    m_tirur = client.post(
        "/api/org/mandalams", headers=sa_headers, json={"name": "Tirur", "district_id": d_id}
    ).json()["id"]
    m_pmna = client.post(
        "/api/org/mandalams", headers=sa_headers, json={"name": "Perinthalmanna", "district_id": d_id}
    ).json()["id"]
    p_tirur = client.post(
        "/api/org/panchayats",
        headers=sa_headers,
        json={"name": "Tirur Municipality", "unit_type": "Municipality", "mandalam_id": m_tirur},
    ).json()["id"]
    p_pmna = client.post(
        "/api/org/panchayats",
        headers=sa_headers,
        json={"name": "Perinthalmanna", "unit_type": "Municipality", "mandalam_id": m_pmna},
    ).json()["id"]
    c_tirur = client.post(
        "/api/org/cities", headers=sa_headers, json={"name": "Tirur Town", "panchayat_id": p_tirur}
    ).json()["id"]
    c_payyan = client.post(
        "/api/org/cities", headers=sa_headers, json={"name": "Payyanangadi", "panchayat_id": p_tirur}
    ).json()["id"]
    c_pmna = client.post(
        "/api/org/cities", headers=sa_headers, json={"name": "Perinthalmanna Town", "panchayat_id": p_pmna}
    ).json()["id"]

    # Super Admin creates District Admin, Mandalam Coord, Panchayat Coord, City Coords
    u_dist = client.post(
        "/api/users",
        headers=sa_headers,
        json={
            "full_name": "District Admin",
            "username": "dist_mlp",
            "phone": "9847000001",
            "password": "password123",
            "role": "district_admin",
            "district_id": d_id,
        },
    )
    assert u_dist.status_code == 201, u_dist.text

    u_mand = client.post(
        "/api/users",
        headers=sa_headers,
        json={
            "full_name": "Tirur Mandalam Coord",
            "username": "mand_tirur",
            "phone": "9847000002",
            "password": "password123",
            "role": "mandalam_coord",
            "mandalam_id": m_tirur,
        },
    )
    assert u_mand.status_code == 201, u_mand.text

    u_panch = client.post(
        "/api/users",
        headers=sa_headers,
        json={
            "full_name": "Tirur Panchayat Coord",
            "username": "panch_tirur",
            "phone": "9847000003",
            "password": "password123",
            "role": "panchayat_coord",
            "panchayat_id": p_tirur,
        },
    )
    assert u_panch.status_code == 201, u_panch.text

    u_city1 = client.post(
        "/api/users",
        headers=sa_headers,
        json={
            "full_name": "Tirur Town Coord",
            "username": "city_tirurtown",
            "phone": "9847000004",
            "password": "password123",
            "role": "city_coord",
            "city_id": c_tirur,
        },
    )
    assert u_city1.status_code == 201, u_city1.text

    u_city2 = client.post(
        "/api/users",
        headers=sa_headers,
        json={
            "full_name": "Payyanangadi Coord",
            "username": "city_payyanangadi",
            "phone": "9847000005",
            "password": "password123",
            "role": "city_coord",
            "city_id": c_payyan,
        },
    )
    assert u_city2.status_code == 201, u_city2.text

    return {
        "sa_headers": sa_headers,
        "d_id": d_id,
        "m_tirur": m_tirur,
        "m_pmna": m_pmna,
        "p_tirur": p_tirur,
        "p_pmna": p_pmna,
        "c_tirur": c_tirur,
        "c_payyan": c_payyan,
        "c_pmna": c_pmna,
        "u_dist": u_dist.json(),
        "u_mand": u_mand.json(),
        "u_panch": u_panch.json(),
        "u_city1": u_city1.json(),
        "u_city2": u_city2.json(),
    }


def test_super_admin_users_crud_and_hierarchy_permissions(client: TestClient):
    ctx = setup_hierarchy_and_users(client)
    sa_headers = ctx["sa_headers"]

    # Super Admin sees all 5 non-super-admin users
    all_users = client.get("/api/users", headers=sa_headers).json()
    assert len(all_users) == 5

    # District Admin sees only 4 lower users (mandalam, panchayat, 2 city), NOT self or super_admin
    dist_headers = auth_header(client, "dist_mlp", "password123")
    dist_users = client.get("/api/users", headers=dist_headers).json()
    assert len(dist_users) == 4
    assert all(u["role"] != "district_admin" for u in dist_users)

    # District Admin can update a lower user (full_name + password reset + move city)
    edited = client.put(
        f"/api/users/{ctx['u_city2']['id']}",
        headers=dist_headers,
        json={
            "full_name": "Payyanangadi Updated",
            "password": "newpassword123",
            "is_active": True,
        },
    )
    assert edited.status_code == 200
    assert edited.json()["full_name"] == "Payyanangadi Updated"
    # Verify new password works
    auth_header(client, "city_payyanangadi", "newpassword123")

    # Mandalam Coord sees panchayat + 2 city coords (3 users) and can update city_coord inside Tirur Mandalam
    mand_headers = auth_header(client, "mand_tirur", "password123")
    mand_users = client.get("/api/users", headers=mand_headers).json()
    assert len(mand_users) == 3

    # Mandalam Coord CANNOT edit District Admin
    forbidden_edit = client.put(
        f"/api/users/{ctx['u_dist']['id']}",
        headers=mand_headers,
        json={"full_name": "Hacked"},
    )
    assert forbidden_edit.status_code == 403

    # Mandalam Coord CANNOT create another Mandalam Coord or District Admin
    assert (
        client.post(
            "/api/users",
            headers=mand_headers,
            json={
                "full_name": "Peer",
                "username": "peer_mand",
                "phone": "9847111111",
                "password": "password123",
                "role": "mandalam_coord",
                "mandalam_id": ctx["m_tirur"],
            },
        ).status_code
        == 403
    )


def test_city_coord_strict_scope_isolation(client: TestClient):
    ctx = setup_hierarchy_and_users(client)
    tirur_city_headers = auth_header(client, "city_tirurtown", "password123")

    # Add one donor in Tirur Town and one in Payyanangadi (via Super Admin)
    client.post(
        "/api/donors",
        headers=tirur_city_headers,
        json={
            "full_name": "Tirur Donor",
            "blood_group": "O+",
            "phone": "9847111001",
            "date_of_birth": "1998-05-10",
            "gender": "Male",
            "city_id": ctx["c_tirur"],
        },
    )
    client.post(
        "/api/donors",
        headers=ctx["sa_headers"],
        json={
            "full_name": "Payyan Donor",
            "blood_group": "A+",
            "phone": "9847111002",
            "date_of_birth": "1996-02-15",
            "gender": "Male",
            "city_id": ctx["c_payyan"],
        },
    )

    # Tirur Town city coord only sees Tirur Town donors
    resp = client.get("/api/donors", headers=tirur_city_headers)
    assert resp.status_code == 200
    donors = resp.json()
    assert len(donors) == 1
    assert donors[0]["city_name"] == "Tirur Town"

    # Tirur Town coord attempting to search Payyanangadi must get 403
    assert client.get(f"/api/donors?city_id={ctx['c_payyan']}", headers=tirur_city_headers).status_code == 403

    # Tirur Town coord cannot add donor to Payyanangadi
    assert (
        client.post(
            "/api/donors",
            headers=tirur_city_headers,
            json={
                "full_name": "Unauthorized Donor",
                "blood_group": "O+",
                "phone": "9999999999",
                "date_of_birth": "1999-05-14",
                "gender": "Male",
                "city_id": ctx["c_payyan"],
            },
        ).status_code
        == 403
    )

    # Tirur Town coord cannot list users or create org units
    assert client.get("/api/users", headers=tirur_city_headers).status_code == 403
    assert (
        client.post("/api/org/cities", headers=tirur_city_headers, json={"name": "NewArea", "panchayat_id": ctx["p_tirur"]}).status_code
        == 403
    )


def test_donor_lifecycle_dob_and_1000_donor_bulk_import(client: TestClient):
    ctx = setup_hierarchy_and_users(client)
    city_headers = auth_header(client, "city_tirurtown", "password123")
    sa_headers = ctx["sa_headers"]

    # Create donor with date_of_birth + house_name and verify auto-calculated age, Title Case full_name & search
    created = client.post(
        "/api/donors",
        headers=city_headers,
        json={
            "full_name": "test donor",
            "blood_group": "O-",
            "phone": "9847555111",
            "date_of_birth": "1999-01-10",
            "gender": "Male",
            "house_name": "Rose Villa",
            "city_id": ctx["c_tirur"],
            "address_note": "Near Bus Stand",
            "is_available": True,
        },
    )
    assert created.status_code == 201
    donor = created.json()
    assert donor["full_name"] == "Test Donor"
    assert donor["date_of_birth"] == "1999-01-10"
    assert donor["house_name"] == "Rose Villa"
    assert donor["age"] >= 26
    assert donor["can_donate_now"] is True

    # Search by house_name finds donor
    search_house = client.get("/api/donors?q=Rose Villa", headers=city_headers)
    assert search_house.status_code == 200
    assert len(search_house.json()) == 1
    assert search_house.json()[0]["id"] == donor["id"]

    # Under-18 donor allowed, future DOB rejected
    under_18 = client.post(
        "/api/donors",
        headers=city_headers,
        json={
            "full_name": "Junior Donor",
            "blood_group": "O+",
            "phone": "9847555112",
            "date_of_birth": f"{date.today().year - 16}-01-01",
            "gender": "Male",
            "city_id": ctx["c_tirur"],
        },
    )
    assert under_18.status_code == 201
    assert under_18.json()["age"] < 18

    assert (
        client.post(
            "/api/donors",
            headers=city_headers,
            json={
                "full_name": "Future DOB",
                "blood_group": "O+",
                "phone": "9847555113",
                "date_of_birth": f"{date.today().year + 1}-01-01",
                "gender": "Male",
                "city_id": ctx["c_tirur"],
            },
        ).status_code
        == 422
    )

    # Mark donated today -> 90-day cooldown
    donated = client.post(f"/api/donors/{donor['id']}/mark-donated", headers=city_headers, json={})
    assert donated.status_code == 200
    assert donated.json()["is_eligible"] is False
    assert donated.json()["days_until_eligible"] == 90

    # Sample template download & 1,000-donor Excel import as Super Admin
    csv_tpl = client.get("/api/donors/import-template?format=csv", headers=city_headers)
    assert csv_tpl.status_code == 200
    assert b"full_name,blood_group,phone,date_of_birth" in csv_tpl.content

    wb = Workbook()
    ws = wb.active
    ws.append(["full_name", "blood_group", "phone", "date_of_birth", "gender", "house_name", "city", "is_available"])
    blood_groups = ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"]
    cities = ["Tirur Town", "Payyanangadi", "Perinthalmanna Town"]
    for i in range(1000):
        birth_year = 1975 + (i % 30)
        ws.append([
            f"Bulk Donor {i + 1}",
            blood_groups[i % len(blood_groups)],
            f"98470{i:05d}",
            f"{birth_year:04d}-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}",
            "Male" if i % 2 == 0 else "Female",
            f"House {i + 1}",
            cities[i % len(cities)],
            "Yes",
        ])
    buf = io.BytesIO()
    wb.save(buf)

    import_resp = client.post(
        "/api/donors/import",
        headers=sa_headers,
        files={"file": ("donors_1000.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert import_resp.status_code == 200
    assert import_resp.json()["created_count"] == 1000
    assert len(client.get("/api/donors", headers=sa_headers).json()) == 1002

    # Verify paginated endpoint across 1,002 donors
    p1 = client.get("/api/donors/paginated?page=1&page_size=24", headers=sa_headers)
    assert p1.status_code == 200
    p1_json = p1.json()
    assert p1_json["total"] == 1002
    assert p1_json["page"] == 1
    assert p1_json["page_size"] == 24
    assert p1_json["total_pages"] == 42
    assert len(p1_json["items"]) == 24

    p_last = client.get("/api/donors/paginated?page=999&page_size=24", headers=sa_headers)
    assert p_last.status_code == 200
    p_last_json = p_last.json()
    assert p_last_json["page"] == 42
    assert len(p_last_json["items"]) == 18


def test_duplicate_phone_restriction(client: TestClient):
    ctx = setup_hierarchy_and_users(client)
    sa_headers = ctx["sa_headers"]

    # Register initial donor
    first = client.post(
        "/api/donors",
        headers=sa_headers,
        json={
            "full_name": "First Donor",
            "blood_group": "O+",
            "phone": "9847111001",
            "date_of_birth": "1998-05-10",
            "gender": "Male",
            "city_id": ctx["c_tirur"],
        },
    )
    assert first.status_code == 201
    first_id = first.json()["id"]

    # Exact duplicate in same or different city must fail with 409
    dup_exact = client.post(
        "/api/donors",
        headers=sa_headers,
        json={
            "full_name": "Dup Exact",
            "blood_group": "A+",
            "phone": "9847111001",
            "date_of_birth": "1997-04-11",
            "gender": "Male",
            "city_id": ctx["c_payyan"],
        },
    )
    assert dup_exact.status_code == 409

    # Normalized variants (+91 / leading 0 / spaces) must also fail with 409
    for variant in ["+91 98471 11001", "09847111001", "919847111001"]:
        dup_var = client.post(
            "/api/donors",
            headers=sa_headers,
            json={
                "full_name": "Dup Variant",
                "blood_group": "B+",
                "phone": variant,
                "date_of_birth": "1997-04-11",
                "gender": "Female",
                "city_id": ctx["c_pmna"],
            },
        )
        assert dup_var.status_code == 409

    # Register second distinct donor
    second = client.post(
        "/api/donors",
        headers=sa_headers,
        json={
            "full_name": "Second Donor",
            "blood_group": "AB+",
            "phone": "9847222002",
            "date_of_birth": "1995-03-20",
            "gender": "Male",
            "city_id": ctx["c_tirur"],
        },
    )
    assert second.status_code == 201
    second_id = second.json()["id"]

    # Updating first donor with own phone succeeds; updating second donor to first's phone fails with 409
    assert (
        client.put(
            f"/api/donors/{first_id}",
            headers=sa_headers,
            json={"full_name": "First Donor Renamed", "phone": "9847111001"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/donors/{second_id}",
            headers=sa_headers,
            json={"phone": "+919847111001"},
        ).status_code
        == 409
    )

    # Bulk CSV import upserts existing donor by phone (updates house_name/DOB) and rejects in-file duplicate
    csv_body = "\n".join([
        "full_name,blood_group,phone,date_of_birth,gender,house_name,area",
        "First Donor Updated,O+,+91 9847111001,1994-01-01,Male,Rose Villa,Tirur Town",
        "Fresh Valid,A-,9847999000,1996-06-15,Female,Green House,Tirur Town",
        "File Duplicate,B+,09847999000,1996-06-15,Male,Other House,Payyanangadi",
    ]).encode("utf-8")
    imp = client.post(
        "/api/donors/import",
        headers=sa_headers,
        files={"file": ("upsert_check.csv", csv_body, "text/csv")},
    )
    assert imp.status_code == 200
    imp_json = imp.json()
    assert imp_json["created_count"] == 1
    assert imp_json["updated_count"] == 1
    assert imp_json["skipped_count"] == 1
    assert "repeated in this file" in imp_json["errors"][0]["reason"].lower()

    # Verify first donor was updated in-place (not duplicated) with new house_name and DOB
    all_donors = client.get("/api/donors", headers=sa_headers).json()
    matching = [d for d in all_donors if d["id"] == first_id]
    assert len(matching) == 1
    assert matching[0]["full_name"] == "First Donor Updated"
    assert matching[0]["house_name"] == "Rose Villa"
    assert matching[0]["date_of_birth"] == "1994-01-01"

    # Partial update CSV (phone + house_name only) updates house_name while preserving existing fields
    partial_csv = "\n".join([
        "phone,house_name",
        "9847222002,White House",
    ]).encode("utf-8")
    imp2 = client.post(
        "/api/donors/import",
        headers=sa_headers,
        files={"file": ("partial_house.csv", partial_csv, "text/csv")},
    )
    assert imp2.status_code == 200
    assert imp2.json()["updated_count"] == 1
    updated_second = [d for d in client.get("/api/donors", headers=sa_headers).json() if d["id"] == second_id][0]
    assert updated_second["house_name"] == "White House"
    assert updated_second["full_name"] == "Second Donor"

    # Out-of-scope city coordinator cannot update another Area's donor via CSV import
    payyan_headers = auth_header(client, "city_payyanangadi", "password123")
    cross_scope = client.post(
        "/api/donors/import",
        headers=payyan_headers,
        files={"file": ("cross_scope.csv", partial_csv, "text/csv")},
    )
    assert cross_scope.status_code == 200
    assert cross_scope.json()["updated_count"] == 0
    assert cross_scope.json()["skipped_count"] == 1
    assert "outside your allowed scope" in cross_scope.json()["errors"][0]["reason"].lower()


def test_delete_location_units_and_permissions(client: TestClient):
    ctx = setup_hierarchy_and_users(client)
    sa_headers = ctx["sa_headers"]
    dist_headers = auth_header(client, "dist_mlp", "password123")
    mand_headers = auth_header(client, "mand_tirur", "password123")
    panch_headers = auth_header(client, "panch_tirur", "password123")

    # Area coord cannot delete an Area
    city_headers = auth_header(client, "city_tirurtown", "password123")
    assert client.delete(f"/api/org/cities/{ctx['c_tirur']}", headers=city_headers).status_code == 403

    # Panchayat coord cannot delete Panchayat or Mandalam, can delete Area inside own Panchayat
    assert client.delete(f"/api/org/panchayats/{ctx['p_tirur']}", headers=panch_headers).status_code == 403
    assert client.delete(f"/api/org/cities/{ctx['c_payyan']}", headers=panch_headers).status_code == 200

    # Mandalam coord cannot delete Mandalam or District, nor Area in another Mandalam, can delete own Panchayat
    assert client.delete(f"/api/org/mandalams/{ctx['m_tirur']}", headers=mand_headers).status_code == 403
    assert client.delete(f"/api/org/cities/{ctx['c_pmna']}", headers=mand_headers).status_code == 403
    assert client.delete(f"/api/org/panchayats/{ctx['p_tirur']}", headers=mand_headers).status_code == 200

    # District admin cannot delete District, can delete Mandalam in District
    assert client.delete(f"/api/org/districts/{ctx['d_id']}", headers=dist_headers).status_code == 403
    assert client.delete(f"/api/org/mandalams/{ctx['m_pmna']}", headers=dist_headers).status_code == 200

    # Super Admin can delete entire District cleanly (cascades remaining units)
    assert client.delete(f"/api/org/districts/{ctx['d_id']}", headers=sa_headers).status_code == 200
    org = client.get("/api/org/hierarchy", headers=sa_headers).json()
    assert org["districts"] == []
    assert org["mandalams"] == []
    assert org["panchayats"] == []
    assert org["cities"] == []


def test_health_and_postgres_sql_translator(client: TestClient):
    from app.database import translate_sql_for_postgres

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "sqlite"

    translated = translate_sql_for_postgres(
        "UPDATE donors SET notes = 'keep ? LIKE literal', updated_at = datetime('now') WHERE full_name LIKE ? AND id = ?"
    )
    assert "'keep ? LIKE literal'" in translated
    assert "ILIKE %s AND id = %s" in translated
    assert "to_char(timezone('UTC', now()), 'YYYY-MM-DD HH24:MI:SS')" in translated


def test_bulk_import_auto_create_missing_areas_and_permissions(client: TestClient):
    ctx = setup_hierarchy_and_users(client)
    sa_headers = ctx["sa_headers"]
    panch_headers = auth_header(client, "panch_tirur", "password123")
    city_headers = auth_header(client, "city_tirurtown", "password123")

    csv_payload = (
        "full_name,blood_group,phone,date_of_birth,gender,house_name,area,panchayat\n"
        "Alice NewArea,O+,9847700001,1998-04-12,Female,Rose Villa,Brand New Area,\n"
        "Bob SameNewArea,A+,9847700002,1997-05-10,Male,Green House,Brand New Area,\n"
        "Charlie ExplicitPanch,B+,9847700003,1996-06-15,Male,Hill View,PMNA Auto Area,Perinthalmanna\n"
        "Missing Gender,O+,9847700010,1996-06-15,,Blue House,Brand New Area,\n"
        "Missing House,O+,9847700011,1996-06-15,Male,,Brand New Area,\n"
        "Bad Row,INVALID,9847700004,1996-06-15,Male,Test House,Should Not Exist Area,\n"
    ).encode("utf-8")

    # Area coordinator cannot auto-create areas
    forbidden_city = client.post(
        "/api/donors/import",
        headers=city_headers,
        data={"create_missing_areas": "true"},
        files={"file": ("new_areas.csv", csv_payload, "text/csv")},
    )
    assert forbidden_city.status_code == 403

    # Super Admin with create_missing_areas=true & default_panchayat_id auto-creates valid areas
    resp = client.post(
        "/api/donors/import",
        headers=sa_headers,
        data={
            "create_missing_areas": "true",
            "default_panchayat_id": str(ctx["p_tirur"]),
        },
        files={"file": ("new_areas.csv", csv_payload, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["created_count"] == 3
    assert body["skipped_count"] == 3
    assert any("gender" in err["reason"].lower() for err in body["errors"])
    assert any("house_name" in err["reason"].lower() for err in body["errors"])
    assert body["created_areas_count"] == 2
    assert "Brand New Area (Tirur Municipality)" in body["created_areas"]
    assert "PMNA Auto Area (Perinthalmanna)" in body["created_areas"]

    org = client.get("/api/org/hierarchy", headers=sa_headers).json()
    city_names = {c["name"] for c in org["cities"]}
    assert "Brand New Area" in city_names
    assert "PMNA Auto Area" in city_names
    assert "Should Not Exist Area" not in city_names

    # Panchayat coordinator can auto-create within own Panchayat, but not another Panchayat
    p_bad = client.post(
        "/api/donors/import",
        headers=panch_headers,
        data={
            "create_missing_areas": "true",
            "default_panchayat_id": str(ctx["p_pmna"]),
        },
        files={
            "file": (
                "p_bad.csv",
                b"full_name,blood_group,phone,date_of_birth,gender,house_name,area\nDave,O+,9847700005,1995-01-01,Male,Oak Villa,Outside Area\n",
                "text/csv",
            )
        },
    )
    assert p_bad.status_code == 403

    p_ok = client.post(
        "/api/donors/import",
        headers=panch_headers,
        data={"create_missing_areas": "true"},
        files={
            "file": (
                "p_ok.csv",
                b"full_name,blood_group,phone,date_of_birth,gender,house_name,area\nEva Panch,AB+,9847700006,1995-02-02,Female,Pearl House,Tirur East Ward\n",
                "text/csv",
            )
        },
    )
    assert p_ok.status_code == 200, p_ok.text
    assert p_ok.json()["created_count"] == 1
    assert p_ok.json()["created_areas_count"] == 1
