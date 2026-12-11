from datetime import date
import os
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient

from app.config import DB_PATH
from app.main import app
from app.seed import seed_demo_data


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_bloodlink.db"
    monkeypatch.setattr("app.config.DB_PATH", test_db)
    monkeypatch.setattr("app.database.DB_PATH", test_db)
    monkeypatch.setattr("app.auth.DB_PATH", test_db)
    monkeypatch.setattr("app.seed.DB_PATH", test_db)
    monkeypatch.setattr("app.main.DB_PATH", test_db)
    seed_demo_data(test_db)
    with TestClient(app) as c:
        yield c


def auth_header(client: TestClient, username: str, password: str = "password123") -> dict:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_city_coord_strict_scope_isolation(client: TestClient):
    tirur_city_headers = auth_header(client, "city_tirurtown")
    payyan_headers = auth_header(client, "city_payyanangadi")

    # Tirur Town city coord only sees Tirur Town donors
    resp = client.get("/api/donors", headers=tirur_city_headers)
    assert resp.status_code == 200
    donors = resp.json()
    assert len(donors) > 0
    assert all(d["city_name"] == "Tirur Town" for d in donors)

    # Find Payyanangadi city_id via its own coord
    payyan_org = client.get("/api/org/hierarchy", headers=payyan_headers).json()
    payyan_city_id = payyan_org["cities"][0]["id"]

    # Tirur Town coord attempting to search Payyanangadi must get 403
    forbidden = client.get(f"/api/donors?city_id={payyan_city_id}", headers=tirur_city_headers)
    assert forbidden.status_code == 403

    # Tirur Town coord cannot add donor to Payyanangadi
    add_forbidden = client.post(
        "/api/donors",
        headers=tirur_city_headers,
        json={
            "full_name": "Unauthorized Donor",
            "blood_group": "O+",
            "phone": "9999999999",
            "date_of_birth": "1999-05-14",
            "gender": "Male",
            "city_id": payyan_city_id,
        },
    )
    assert add_forbidden.status_code == 403

    # Tirur Town coord cannot list or create coordinators or org units
    assert client.get("/api/coordinators", headers=tirur_city_headers).status_code == 403
    assert (
        client.post("/api/org/cities", headers=tirur_city_headers, json={"name": "NewArea", "panchayat_id": 1}).status_code
        == 403
    )


def test_panchayat_mandalam_district_hierarchy_permissions(client: TestClient):
    panchayat_headers = auth_header(client, "panchayat_tirur")
    mandalam_headers = auth_header(client, "mandalam_tirur")
    district_headers = auth_header(client, "district_malappuram")

    # Panchayat coord sees multiple cities within Tirur Municipality only
    p_donors = client.get("/api/donors", headers=panchayat_headers).json()
    p_cities = {d["city_name"] for d in p_donors}
    assert {"Tirur Town", "Payyanangadi", "Chembra"}.issubset(p_cities)
    assert all(d["panchayat_name"] == "Tirur Municipality" for d in p_donors)

    # Panchayat coord can create a new City inside their Panchayat and a City Coordinator for it
    p_org = client.get("/api/org/hierarchy", headers=panchayat_headers).json()
    tirur_muni_id = p_org["panchayats"][0]["id"]
    new_city = client.post(
        "/api/org/cities",
        headers=panchayat_headers,
        json={"name": "Thazhepalam", "panchayat_id": tirur_muni_id},
    )
    assert new_city.status_code == 201
    new_city_id = new_city.json()["id"]

    new_coord = client.post(
        "/api/coordinators",
        headers=panchayat_headers,
        json={
            "full_name": "Kiran Das",
            "username": "city_thazhepalam",
            "phone": "9847999000",
            "password": "password123",
            "role": "city_coord",
            "city_id": new_city_id,
        },
    )
    assert new_coord.status_code == 201
    assert new_coord.json()["scope"]["city_name"] == "Thazhepalam"

    # Panchayat coord cannot create another Panchayat coord
    invalid_role = client.post(
        "/api/coordinators",
        headers=panchayat_headers,
        json={
            "full_name": "Peer",
            "username": "peer_panch",
            "phone": "9847999001",
            "password": "password123",
            "role": "panchayat_coord",
            "panchayat_id": tirur_muni_id,
        },
    )
    assert invalid_role.status_code == 403

    # Mandalam coord sees Tirur Mandalam only (not Perinthalmanna)
    m_donors = client.get("/api/donors", headers=mandalam_headers).json()
    assert all(d["mandalam_name"] == "Tirur" for d in m_donors)
    assert len({d["panchayat_name"] for d in m_donors}) >= 3

    # District admin sees both Tirur and Perinthalmanna
    d_donors = client.get("/api/donors", headers=district_headers).json()
    assert {"Tirur", "Perinthalmanna"}.issubset({d["mandalam_name"] for d in d_donors})


def test_donor_lifecycle_eligibility_and_compatible_filter(client: TestClient):
    city_headers = auth_header(client, "city_tirurtown")
    city_org = client.get("/api/org/hierarchy", headers=city_headers).json()
    tirur_town_id = city_org["cities"][0]["id"]

    # Create donor with date_of_birth and verify auto-calculated age
    created = client.post(
        "/api/donors",
        headers=city_headers,
        json={
            "full_name": "Test Donor",
            "blood_group": "O-",
            "phone": "9847555111",
            "date_of_birth": "1999-01-10",
            "gender": "Male",
            "city_id": tirur_town_id,
            "address_note": "Near Bus Stand",
            "is_available": True,
        },
    )
    assert created.status_code == 201
    donor = created.json()
    assert donor["date_of_birth"] == "1999-01-10"
    assert donor["age"] >= 26
    assert donor["can_donate_now"] is True
    assert donor["is_eligible"] is True

    # Under-18 donor rejected
    underage = client.post(
        "/api/donors",
        headers=city_headers,
        json={
            "full_name": "Minor Donor",
            "blood_group": "O+",
            "phone": "9847555112",
            "date_of_birth": f"{date.today().year - 16}-01-01",
            "gender": "Male",
            "city_id": tirur_town_id,
        },
    )
    assert underage.status_code == 422

    # Mark donated today -> enters 90-day cooldown
    donated = client.post(
        f"/api/donors/{donor['id']}/mark-donated",
        headers=city_headers,
        json={},
    )
    assert donated.status_code == 200
    d_json = donated.json()
    assert d_json["last_donated_date"] == date.today().isoformat()
    assert d_json["is_eligible"] is False
    assert d_json["can_donate_now"] is False
    assert d_json["days_until_eligible"] == 90

    # Compatible search for AB+ returns multiple compatible blood groups
    compat = client.get(
        "/api/donors?blood_group=AB%2B&include_compatible=true&only_available=true",
        headers=city_headers,
    )
    assert compat.status_code == 200
    assert all(d["can_donate_now"] for d in compat.json())

    # Delete donor
    deleted = client.delete(f"/api/donors/{donor['id']}", headers=city_headers)
    assert deleted.status_code == 200


def test_sample_templates_and_1000_donor_bulk_import(client: TestClient):
    import io
    from openpyxl import Workbook

    city_headers = auth_header(client, "city_tirurtown")
    district_headers = auth_header(client, "district_malappuram")

    # 1. Sample CSV & Excel templates download cleanly with date_of_birth
    csv_tpl = client.get("/api/donors/import-template?format=csv", headers=city_headers)
    assert csv_tpl.status_code == 200
    assert b"full_name,blood_group,phone,date_of_birth" in csv_tpl.content

    xlsx_tpl = client.get("/api/donors/import-template?format=xlsx", headers=district_headers)
    assert xlsx_tpl.status_code == 200
    assert xlsx_tpl.content[:2] == b"PK"  # ZIP/XLSX magic bytes

    # 2. Import 1,000 donors via Excel (.xlsx) with date_of_birth as District Admin
    wb = Workbook()
    ws = wb.active
    ws.append(["full_name", "blood_group", "phone", "date_of_birth", "gender", "city", "is_available"])
    blood_groups = ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"]
    cities = ["Tirur Town", "Payyanangadi", "Chembra", "Tanur Town"]
    for i in range(1000):
        birth_year = 1975 + (i % 30)
        ws.append([
            f"Bulk Donor {i + 1}",
            blood_groups[i % len(blood_groups)],
            f"98470{i:05d}",
            f"{birth_year:04d}-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}",
            "Male" if i % 2 == 0 else "Female",
            cities[i % len(cities)],
            "Yes",
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    before_count = len(client.get("/api/donors", headers=district_headers).json())
    import_resp = client.post(
        "/api/donors/import",
        headers=district_headers,
        files={"file": ("donors_1000.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert import_resp.status_code == 200, import_resp.text
    summary = import_resp.json()
    assert summary["total_rows"] == 1000
    assert summary["created_count"] == 1000
    assert summary["skipped_count"] == 0

    after_count = len(client.get("/api/donors", headers=district_headers).json())
    assert after_count == before_count + 1000

    # 3. City coordinator CSV import enforces city scope, supports DOB + age fallback, & reports errors
    csv_payload = (
        "full_name,blood_group,phone,date_of_birth,age,city\n"
        "Local Valid DOB,O+,9847900001,2000-04-12,,Tirur Town\n"
        "Blank City Uses Own Scope,A+,9847900002,,28,\n"
        "Outside City Blocked,B+,9847900003,1996-02-01,,Payyanangadi\n"
        "Bad Age,O-,9847900004,2015-01-01,,Tirur Town\n"
    ).encode("utf-8")

    city_import = client.post(
        "/api/donors/import",
        headers=city_headers,
        files={"file": ("city_batch.csv", csv_payload, "text/csv")},
    )
    assert city_import.status_code == 200
    c_sum = city_import.json()
    assert c_sum["total_rows"] == 4
    assert c_sum["created_count"] == 2
    assert c_sum["skipped_count"] == 2
    assert len(c_sum["errors"]) == 2

