from datetime import date, timedelta
from pathlib import Path

from .auth import hash_password
from .config import DB_PATH
from .database import db_session, init_db


def seed_demo_data(db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with db_session(db_path) as conn:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM districts").fetchone()["cnt"]
        if existing > 0:
            return

        # 1. District (Top level - no state level)
        cur = conn.execute("INSERT INTO districts (name) VALUES (?)", ("Malappuram",))
        district_id = cur.lastrowid

        # 2. Mandalams
        cur = conn.execute(
            "INSERT INTO mandalams (name, district_id) VALUES (?, ?)",
            ("Tirur", district_id),
        )
        m_tirur_id = cur.lastrowid

        cur = conn.execute(
            "INSERT INTO mandalams (name, district_id) VALUES (?, ?)",
            ("Perinthalmanna", district_id),
        )
        m_pmna_id = cur.lastrowid

        # 3. Panchayats / Municipalities
        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            ("Tirur Municipality", "Municipality", m_tirur_id),
        )
        p_tirur_muni_id = cur.lastrowid

        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            ("Tanur", "Panchayat", m_tirur_id),
        )
        p_tanur_id = cur.lastrowid

        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            ("BP Angadi", "Panchayat", m_tirur_id),
        )
        p_bp_id = cur.lastrowid

        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            ("Perinthalmanna Municipality", "Municipality", m_pmna_id),
        )
        p_pmna_muni_id = cur.lastrowid

        cur = conn.execute(
            "INSERT INTO panchayats (name, unit_type, mandalam_id) VALUES (?, ?, ?)",
            ("Angadipuram", "Panchayat", m_pmna_id),
        )
        p_angadi_id = cur.lastrowid

        # 4. Cities / Areas
        cities_data = [
            ("Tirur Town", p_tirur_muni_id),
            ("Payyanangadi", p_tirur_muni_id),
            ("Chembra", p_tirur_muni_id),
            ("Tanur Town", p_tanur_id),
            ("Ottumpuram", p_tanur_id),
            ("BP Angadi", p_bp_id),
            ("Thalakkadathur", p_bp_id),
            ("Perinthalmanna Town", p_pmna_muni_id),
            ("Jubilee Road", p_pmna_muni_id),
            ("Angadipuram", p_angadi_id),
            ("Valambur", p_angadi_id),
        ]
        city_ids = {}
        for cname, pid in cities_data:
            c = conn.execute(
                "INSERT INTO cities (name, panchayat_id) VALUES (?, ?)", (cname, pid)
            )
            city_ids[cname] = c.lastrowid

        # 5. Demo Coordinators across every hierarchy tier
        demo_pw = hash_password("password123")
        users = [
            (
                "district_malappuram",
                "Dr. Shameer Ali",
                "9847001001",
                demo_pw,
                "district_admin",
                district_id,
                None,
                None,
                None,
            ),
            (
                "mandalam_tirur",
                "Rashid K",
                "9847002001",
                demo_pw,
                "mandalam_coord",
                district_id,
                m_tirur_id,
                None,
                None,
            ),
            (
                "mandalam_pmna",
                "Najeeb Rahman",
                "9847002002",
                demo_pw,
                "mandalam_coord",
                district_id,
                m_pmna_id,
                None,
                None,
            ),
            (
                "panchayat_tirur",
                "Faisal Babu",
                "9847003001",
                demo_pw,
                "panchayat_coord",
                district_id,
                m_tirur_id,
                p_tirur_muni_id,
                None,
            ),
            (
                "city_tirurtown",
                "Arjun Menon",
                "9847004001",
                demo_pw,
                "city_coord",
                district_id,
                m_tirur_id,
                p_tirur_muni_id,
                city_ids["Tirur Town"],
            ),
            (
                "city_payyanangadi",
                "Salman Faris",
                "9847004002",
                demo_pw,
                "city_coord",
                district_id,
                m_tirur_id,
                p_tirur_muni_id,
                city_ids["Payyanangadi"],
            ),
        ]
        user_ids = {}
        for uname, fname, phone, pw, role, did, mid, pid, cid in users:
            u = conn.execute(
                """
                INSERT INTO users (
                    username, full_name, phone, password_hash, role,
                    district_id, mandalam_id, panchayat_id, city_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uname, fname, phone, pw, role, did, mid, pid, cid),
            )
            user_ids[uname] = u.lastrowid

        # 6. Realistic Sample Donors
        today = date.today()
        d_140 = (today - timedelta(days=140)).isoformat()
        d_105 = (today - timedelta(days=105)).isoformat()
        d_35 = (today - timedelta(days=35)).isoformat()
        d_18 = (today - timedelta(days=18)).isoformat()

        sample_donors = [
            ("Muhammed Ashiq", "O+", "9847111001", 26, "Male", "Tirur Town", "Near Railway Station", None, 1, "Available anytime after 5 PM"),
            ("Ananya Krishnan", "A+", "9847111002", 24, "Female", "Tirur Town", "Town Hall Road", d_140, 1, ""),
            ("Nihal Shareef", "B+", "9847111003", 31, "Male", "Tirur Town", "Civil Station Ward", d_35, 1, "Donated at Tirur Taluk Hospital"),
            ("Akhil Raj", "O-", "9847111004", 29, "Male", "Tirur Town", "Ring Road", d_105, 1, "Universal donor - emergency ready"),
            ("Fathima Suhara", "AB+", "9847111005", 22, "Female", "Tirur Town", "Bus Stand Area", None, 0, "Currently out of station"),
            ("Jishnu Dev", "A-", "9847111006", 27, "Male", "Tirur Town", "Market Road", None, 1, ""),
            ("Shafeeq PK", "B-", "9847111007", 34, "Male", "Payyanangadi", "Masjid Road", d_140, 1, ""),
            ("Meera Nair", "O+", "9847111008", 25, "Female", "Payyanangadi", "School Junction", None, 1, ""),
            ("Riyas Ali", "AB-", "9847111009", 30, "Male", "Payyanangadi", "River Side", d_18, 1, "Resting after recent donation"),
            ("Hiba Nasrin", "A+", "9847111010", 23, "Female", "Chembra", "Chembra Center", None, 1, ""),
            ("Sanoop Kumar", "O+", "9847111011", 33, "Male", "Chembra", "Panchayat Office Rd", d_105, 1, ""),
            ("Aslam K", "B+", "9847111012", 28, "Male", "Tanur Town", "Harbour Road", None, 1, ""),
            ("Sreejith P", "O-", "9847111013", 36, "Male", "Tanur Town", "Railway Gate", d_140, 1, ""),
            ("Noora Jahan", "A+", "9847111014", 21, "Female", "Ottumpuram", "Beach Road", None, 1, ""),
            ("Farhan M", "B+", "9847111015", 29, "Male", "BP Angadi", "Bypass Junction", d_35, 1, ""),
            ("Vineeth Mohan", "O+", "9847111016", 32, "Male", "Thalakkadathur", "Main Road", None, 1, ""),
            ("Ameen Rasheed", "A+", "9847111017", 27, "Male", "Perinthalmanna Town", "KIMS Hospital Rd", d_140, 1, "Works near hospital"),
            ("Lakshmi Priya", "O+", "9847111018", 24, "Female", "Perinthalmanna Town", "Al Shifa Road", None, 1, ""),
            ("Deepak V", "B-", "9847111019", 35, "Male", "Jubilee Road", "Jubilee Junction", None, 1, ""),
            ("Suhail Ahmed", "AB+", "9847111020", 28, "Male", "Angadipuram", "Temple Road", d_105, 1, ""),
            ("Kavya Menon", "O-", "9847111021", 26, "Female", "Valambur", "Post Office Rd", None, 1, ""),
        ]

        creator_id = user_ids["district_malappuram"]
        for idx, (fname, bg, phone, age, gender, cname, addr, last_dt, avail, notes) in enumerate(sample_donors, start=1):
            dob_month = ((idx * 3) % 12) + 1
            dob_day = ((idx * 5) % 27) + 1
            dob_year = today.year - age - (1 if (dob_month, dob_day) > (today.month, today.day) else 0)
            dob_str = date(dob_year, dob_month, dob_day).isoformat()
            conn.execute(
                """
                INSERT INTO donors (
                    full_name, blood_group, phone, whatsapp, date_of_birth, age, gender,
                    city_id, address_note, last_donated_date, is_available, notes, added_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fname,
                    bg,
                    phone,
                    phone,
                    dob_str,
                    age,
                    gender,
                    city_ids[cname],
                    addr,
                    last_dt,
                    avail,
                    notes,
                    creator_id,
                ),
            )
