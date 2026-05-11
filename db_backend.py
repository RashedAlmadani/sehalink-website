"""
db_backend.py — SehaLink Main Backend API
------------------------------------------
Handles:
  - SQLite database initialization & seeding
  - User registration & login (bcrypt hashed passwords)
  - Doctor listings & specialty filtering
  - Appointment booking & time slot management
  - Admin panel endpoints

Run with:
  python3 db_backend.py
API available at: http://localhost:5000
"""

import sqlite3
import bcrypt
import os
import re
from datetime import datetime, date, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from security import (
    init_security,
    sanitize_string,
    sanitize_email,
    sanitize_int,
    sanitize_phone,
    sanitize_person_name,
    sanitize_emirates_id,
    validate_password,
    validate_iso_date,
    revoke_jti,
)
import importlib, ai_backend as _ai_mod
importlib.reload(_ai_mod)
from ai_backend import ai_blueprint
from dubai_doctors_data import DUBAI_DOCTOR_ROWS

# ── App Setup ──────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder=".", static_url_path="")

# Use environment variable for secret key in production (Railway sets this automatically)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "sehalink-flask-secret-key-change-in-production")

limiter, jwt = init_security(app)
app.register_blueprint(ai_blueprint)

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

# ── Database Helpers ───────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error:
        pass
    return conn


def log_admin_action(action: str, detail: str = "") -> None:
    """Persist admin changes for the Activity log (best-effort)."""
    try:
        admin_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        admin_id = None
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO admin_activity_log (admin_user_id, action, detail) VALUES (?,?,?)",
            (admin_id, (action or "")[:120], (detail or "")[:4000]),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def log_system_activity(action: str, detail: str = "") -> None:
    """Log patient or system events (admin_user_id NULL) for the admin Activity panel."""
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO admin_activity_log (admin_user_id, action, detail) VALUES (?,?,?)",
            (None, (action or "")[:120], (detail or "")[:4000]),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def migrate_schema(c):
    """Additive schema for upgrades (safe on existing DBs)."""
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """
    )
    c.execute("CREATE INDEX IF NOT EXISTS idx_ai_chat_session ON ai_chat_messages(session_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_ai_chat_user ON ai_chat_messages(user_id)")
    for stmt in (
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uniq_appt_slot_confirmed
        ON appointments(slot_id) WHERE status = 'confirmed'
        """,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uniq_timeslot_doctor_datetime
        ON time_slots(doctor_id, slot_date, slot_time)
        """,
    ):
        try:
            c.execute(stmt)
        except sqlite3.OperationalError:
            pass

    try:
        c.execute("ALTER TABLE doctors ADD COLUMN hospital TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS admin_activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_user_id INTEGER,
            action TEXT NOT NULL,
            detail TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (admin_user_id) REFERENCES users(id)
        )
        """
    )
    c.execute("CREATE INDEX IF NOT EXISTS idx_admin_activity_created ON admin_activity_log(created_at)")

    # Align legacy rows with login/register normalization (trim + lower).
    try:
        c.execute(
            """
            UPDATE users
            SET email = lower(trim(email))
            WHERE email IS NOT NULL AND trim(email) != ''
            """
        )
    except sqlite3.OperationalError:
        pass

    for col_sql in (
        "ALTER TABLE users ADD COLUMN emirates_id TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN date_of_birth TEXT DEFAULT ''",
        "ALTER TABLE appointments ADD COLUMN insurance_provider_id INTEGER",
        "ALTER TABLE appointments ADD COLUMN fee_before_insurance_aed INTEGER",
        "ALTER TABLE appointments ADD COLUMN patient_estimated_pay_aed INTEGER",
        "ALTER TABLE appointments ADD COLUMN insurance_estimated_cover_aed INTEGER",
    ):
        try:
            c.execute(col_sql)
        except sqlite3.OperationalError:
            pass

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS insurance_providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            patient_copay_percent INTEGER NOT NULL DEFAULT 20,
            sort_order INTEGER NOT NULL DEFAULT 0
        )
        """
    )


INSURANCE_PROVIDER_SEED = [
    ("Daman — Thiqa / National Health Insurance (UAE)", 10, 1),
    ("ADNIC — Abu Dhabi National Insurance Company", 15, 2),
    ("AXA Gulf (Green Crescent)", 20, 3),
    ("MetLife Alico — UAE health plans", 18, 4),
    ("Sukoon Insurance (formerly Oman Insurance)", 22, 5),
    ("NLG — National Life & General (UAE)", 20, 6),
    ("Takaful Emarat", 12, 7),
    ("Dubai Insurance Company (DIN)", 16, 8),
    ("Union Insurance (UAE)", 25, 9),
    ("Cigna Insurance Middle East", 15, 10),
]


def _parse_available_days(s: str) -> set[int]:
    """Map 'Mon,Tue' to {0,1} where Monday=0 (matches date.weekday())."""
    if not s:
        return {0, 1, 2, 3, 4}
    name_to_wd = {
        "mon": 0,
        "tue": 1,
        "wed": 2,
        "thu": 3,
        "fri": 4,
        "sat": 5,
        "sun": 6,
    }
    out = set()
    for part in s.split(","):
        key = part.strip()[:3].lower()
        if key in name_to_wd:
            out.add(name_to_wd[key])
    return out or {0, 1, 2, 3, 4}


def _slot_times_for_doctor(doctor_id: int) -> list[str]:
    """30-minute slots 08:00–17:00; slight variation by doctor id."""
    times = []
    for hour in range(8, 18):
        for minute in (0, 30):
            if hour >= 17 and minute > 0:
                break
            times.append(f"{hour:02d}:{minute:02d}")
    if doctor_id % 5 == 0:
        times = [t for t in times if t < "12:30" or t >= "14:00"]
    elif doctor_id % 5 == 2:
        times = [t for t in times if t >= "09:00"]
    return times


def seed_slots_for_doctor(conn, doctor_id: int, available_days: str, days_ahead: int = 120):
    """Insert recurring time slots from tomorrow for allowed weekdays (default ~90 days)."""
    c = conn.cursor()
    allowed = _parse_available_days(available_days or "")
    times = _slot_times_for_doctor(doctor_id)
    today = date.today()
    rows = []
    for offset in range(1, days_ahead + 1):
        d = today + timedelta(days=offset)
        if d.weekday() not in allowed:
            continue
        ds = d.isoformat()
        for t in times:
            rows.append((doctor_id, ds, t, 0))
    if rows:
        c.executemany(
            "INSERT OR IGNORE INTO time_slots (doctor_id, slot_date, slot_time, is_booked) VALUES (?,?,?,?)",
            rows,
        )


def init_db():
    """Create all tables and seed initial data."""
    conn = get_db()
    c = conn.cursor()

    # Users table
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            phone TEXT,
            role TEXT DEFAULT 'patient',
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Specialties table
    c.execute("""
        CREATE TABLE IF NOT EXISTS specialties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            icon TEXT NOT NULL,
            description TEXT
        )
    """)

    # Doctors table
    c.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            specialty_id INTEGER NOT NULL,
            bio TEXT,
            rating REAL DEFAULT 4.5,
            experience_years INTEGER DEFAULT 5,
            consultation_fee INTEGER DEFAULT 250,
            available_days TEXT DEFAULT 'Mon,Tue,Wed,Thu',
            image_url TEXT DEFAULT '',
            hospital TEXT DEFAULT '',
            FOREIGN KEY (specialty_id) REFERENCES specialties(id)
        )
    """)

    # Time slots table
    c.execute("""
        CREATE TABLE IF NOT EXISTS time_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doctor_id INTEGER NOT NULL,
            slot_date TEXT NOT NULL,
            slot_time TEXT NOT NULL,
            is_booked INTEGER DEFAULT 0,
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        )
    """)

    # Appointments table
    c.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            slot_id INTEGER NOT NULL,
            status TEXT DEFAULT 'confirmed',
            notes TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(id),
            FOREIGN KEY (slot_id) REFERENCES time_slots(id)
        )
    """)

    migrate_schema(c)
    conn.commit()

    if c.execute("SELECT COUNT(*) FROM insurance_providers").fetchone()[0] == 0:
        c.executemany(
            "INSERT INTO insurance_providers (name, patient_copay_percent, sort_order) VALUES (?,?,?)",
            INSURANCE_PROVIDER_SEED,
        )
        conn.commit()

    # Seed specialties if empty
    if c.execute("SELECT COUNT(*) FROM specialties").fetchone()[0] == 0:
        specialties = [
            ("General Practice",    "fa-stethoscope",       "Primary care for all ages"),
            ("Cardiology",          "fa-heart",             "Heart and cardiovascular system"),
            ("Dermatology",         "fa-hand-sparkles",     "Skin, hair, and nail conditions"),
            ("Neurology",           "fa-brain",             "Brain and nervous system disorders"),
            ("Pediatrics",          "fa-baby",              "Healthcare for infants and children"),
            ("Orthopedics",         "fa-bone",              "Bones, joints, and muscles"),
            ("Ophthalmology",       "fa-eye",               "Eye care and vision"),
            ("Gynecology",          "fa-venus",             "Women's reproductive health"),
            ("Psychiatry",          "fa-head-side-virus",   "Mental health and behavioral disorders"),
            ("Dentistry",           "fa-tooth",             "Oral and dental health"),
            ("ENT",                 "fa-ear-listen",        "Ear, nose, and throat"),
            ("Endocrinology",       "fa-dna",               "Hormones and metabolic disorders"),
            ("Urology",             "fa-droplet-slash",     "Urinary tract and male reproductive health"),
            ("Gastroenterology",    "fa-utensils",          "Digestive system and gut health"),
            ("Pulmonology",         "fa-lungs",             "Lungs and respiratory conditions"),
            ("Rheumatology",        "fa-person-walking",    "Joints, muscles, and autoimmune diseases"),
            ("Oncology",            "fa-ribbon",            "Cancer diagnosis and treatment"),
            ("Nephrology",          "fa-droplet",           "Kidney health and disease"),
            ("Hematology",          "fa-vial",              "Blood disorders and conditions"),
            ("Radiology",           "fa-x-ray",             "Medical imaging and diagnostics"),
        ]
        c.executemany(
            "INSERT INTO specialties (name, icon, description) VALUES (?,?,?)",
            specialties
        )
        conn.commit()

    # Optional full reset for Dubai demo dataset (dev only — wipes bookings & slots & doctors)
    if os.environ.get("SEHALINK_DUBAI_RESEED") == "1":
        c.execute("DELETE FROM appointments")
        c.execute("DELETE FROM time_slots")
        c.execute("DELETE FROM doctors")
        conn.commit()
        print("[SehaLink] SEHALINK_DUBAI_RESEED=1: cleared doctors, slots, and appointments.")

    # Seed Dubai / UAE doctors if table is empty (158+ doctors from dubai_doctors_data, AED fees, hospitals)
    if c.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0:
        for row in DUBAI_DOCTOR_ROWS:
            c.execute(
                """INSERT INTO doctors
                   (full_name, specialty_id, bio, rating, experience_years, consultation_fee, available_days, hospital)
                   VALUES (?,?,?,?,?,?,?,?)""",
                row,
            )
        conn.commit()

    # Seed time slots from each doctor's available_days (empty DB only)
    if c.execute("SELECT COUNT(*) FROM time_slots").fetchone()[0] == 0:
        for row in c.execute("SELECT id, available_days FROM doctors").fetchall():
            seed_slots_for_doctor(conn, row[0], row[1] or "Mon,Tue,Wed,Thu")
        conn.commit()

    # Create default admin account if not exists
    if c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 0:
        pw_hash = bcrypt.hashpw("Admin@SehaLink1".encode(), bcrypt.gensalt()).decode()
        c.execute(
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?,?,?,?)",
            ("SehaLink Admin", "admin@sehalink.com", pw_hash, "admin")
        )
        conn.commit()

    conn.close()
    print("[SehaLink] Database initialized successfully.")


# ── Static File Serving ────────────────────────────────────────────────────────

@app.route("/")
def serve_index():
    return send_from_directory(".", "index.html")

@app.route("/<path:filename>")
def serve_static(filename):
    return send_from_directory(".", filename)


# ── Auth Endpoints ─────────────────────────────────────────────────────────────

@app.route("/api/insurance-providers", methods=["GET"])
def list_insurance_providers():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, name, patient_copay_percent FROM insurance_providers ORDER BY sort_order, name"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/register", methods=["POST"])
@limiter.limit("10 per hour")
def register():
    data = request.get_json(silent=True) or {}
    full_name = sanitize_person_name(data.get("full_name", ""), 100)
    email     = sanitize_email(data.get("email", ""))
    password  = data.get("password", "") or ""
    password2 = data.get("password_confirm", "") or ""
    phone     = sanitize_phone(data.get("phone", ""), 24)
    emirates  = sanitize_emirates_id(data.get("emirates_id", ""))
    dob_raw   = (data.get("date_of_birth") or "").strip()
    dob       = validate_iso_date(dob_raw) if dob_raw else ""

    if not full_name or not email or not password:
        return jsonify({"error": "Full name, email, and password are required."}), 400
    if not phone:
        return jsonify({"error": "Mobile phone number is required."}), 400
    if not emirates:
        return jsonify(
            {"error": "Valid UAE Emirates ID is required (15 digits, typically starting with 784)."}
        ), 400
    if password != password2:
        return jsonify({"error": "Password and confirmation do not match."}), 400
    if dob_raw and not dob:
        return jsonify({"error": "Date of birth must be a valid date (YYYY-MM-DD) or left empty."}), 400

    valid, msg = validate_password(password)
    if not valid:
        return jsonify({"error": msg}), 400

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO users (full_name, email, password_hash, phone, emirates_id, date_of_birth)
               VALUES (?,?,?,?,?,?)""",
            (full_name, email, pw_hash, phone, emirates, dob or ""),
        )
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        token = create_access_token(
            identity=str(user["id"]),
            additional_claims={"role": user["role"], "name": user["full_name"]}
        )
        return jsonify({"message": "Account created successfully.", "token": token,
                        "user": {"id": user["id"], "name": user["full_name"],
                                 "email": user["email"], "role": user["role"]}}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "An account with this email already exists."}), 409
    finally:
        conn.close()


@app.route("/api/login", methods=["POST"])
@limiter.limit("10 per minute")
def login():
    data     = request.get_json(silent=True) or {}
    email    = sanitize_email(data.get("email", ""))
    password = data.get("password", "") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    conn.close()

    if not user:
        return jsonify({"error": "No account found for that email. Check spelling or sign up first."}), 401

    try:
        pw_ok = bcrypt.checkpw(
            password.encode("utf-8"),
            user["password_hash"].encode("utf-8"),
        )
    except (ValueError, TypeError):
        pw_ok = False

    if not pw_ok:
        return jsonify({"error": "Incorrect password for this account."}), 401

    token = create_access_token(
        identity=str(user["id"]),
        additional_claims={"role": user["role"], "name": user["full_name"]}
    )
    return jsonify({"message": "Login successful.", "token": token,
                    "user": {"id": user["id"], "name": user["full_name"],
                             "email": user["email"], "role": user["role"]}}), 200


@app.route("/api/logout", methods=["POST"])
@jwt_required()
def logout():
    """Invalidate the current access token (client should also clear local storage)."""
    jti = get_jwt().get("jti")
    if jti:
        revoke_jti(jti)
    return jsonify({"message": "Logged out successfully."}), 200


# ── Specialties Endpoint ───────────────────────────────────────────────────────

@app.route("/api/specialties", methods=["GET"])
def get_specialties():
    conn = get_db()
    rows = conn.execute("SELECT * FROM specialties ORDER BY name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# ── Doctors Endpoints ──────────────────────────────────────────────────────────

@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    specialty_id = request.args.get("specialty_id")
    search       = sanitize_string(request.args.get("search", ""), 100)

    conn  = get_db()
    query = """
        SELECT d.*, s.name AS specialty_name, s.icon AS specialty_icon
        FROM doctors d
        JOIN specialties s ON d.specialty_id = s.id
        WHERE 1=1
    """
    params = []
    if specialty_id:
        query += " AND d.specialty_id = ?"
        params.append(sanitize_int(specialty_id, 1))
    if search:
        query += " AND (d.full_name LIKE ? OR s.name LIKE ? OR IFNULL(d.hospital,'') LIKE ?)"
        like = f"%{search}%"
        params += [like, like, like]

    query += " ORDER BY d.rating DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/doctors/<int:doctor_id>", methods=["GET"])
def get_doctor(doctor_id):
    conn = get_db()
    row  = conn.execute("""
        SELECT d.*, s.name AS specialty_name, s.icon AS specialty_icon
        FROM doctors d JOIN specialties s ON d.specialty_id = s.id
        WHERE d.id = ?
    """, (doctor_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Doctor not found."}), 404
    return jsonify(dict(row))


# ── Time Slots Endpoints ───────────────────────────────────────────────────────

@app.route("/api/doctors/<int:doctor_id>/availability-dates", methods=["GET"])
def doctor_availability_dates(doctor_id):
    """Dates (ISO) in the next ~90 days that have at least one slot row for this doctor."""
    conn = get_db()
    exists = conn.execute("SELECT 1 FROM doctors WHERE id=?", (doctor_id,)).fetchone()
    if not exists:
        conn.close()
        return jsonify({"error": "Doctor not found."}), 404
    start = date.today().isoformat()
    end = (date.today() + timedelta(days=120)).isoformat()
    rows = conn.execute(
        """
        SELECT DISTINCT slot_date FROM time_slots
        WHERE doctor_id = ? AND slot_date >= ? AND slot_date <= ?
        ORDER BY slot_date
        """,
        (doctor_id, start, end),
    ).fetchall()
    conn.close()
    return jsonify([r[0] for r in rows])


@app.route("/api/doctors/<int:doctor_id>/slots", methods=["GET"])
def get_slots(doctor_id):
    """
    All slots for one calendar day (booked + free) so the UI can grey out taken times.
    Query: ?date=YYYY-MM-DD (required)
    """
    raw_date = request.args.get("date", "")
    slot_date = validate_iso_date(raw_date)
    conn = get_db()
    doc = conn.execute("SELECT id FROM doctors WHERE id=?", (doctor_id,)).fetchone()
    if not doc:
        conn.close()
        return jsonify({"error": "Doctor not found."}), 404
    if not slot_date:
        conn.close()
        return jsonify({"error": "Query parameter 'date' (YYYY-MM-DD) is required."}), 400

    today = date.today().isoformat()
    if slot_date < today:
        conn.close()
        return jsonify({"error": "Cannot load slots for a past date."}), 400

    rows = conn.execute(
        """
        SELECT id, doctor_id, slot_date, slot_time, is_booked
        FROM time_slots
        WHERE doctor_id = ? AND slot_date = ?
        ORDER BY slot_time
        """,
        (doctor_id, slot_date),
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        d["is_booked"] = bool(d["is_booked"])
        out.append(d)
    return jsonify(out)


# ── Appointment Endpoints ──────────────────────────────────────────────────────

@app.route("/api/appointments", methods=["POST"])
@jwt_required()
def book_appointment():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    doctor_id = sanitize_int(data.get("doctor_id", 0), 1)
    slot_id = sanitize_int(data.get("slot_id", 0), 1)
    notes = sanitize_string(data.get("notes", ""), 500)
    ins_id = sanitize_int(data.get("insurance_provider_id", 0), 1)

    if ins_id < 1:
        return jsonify(
            {"error": "Please select your insurance provider to view estimated pricing, then confirm."}
        ), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        prov = conn.execute(
            "SELECT id, name, patient_copay_percent FROM insurance_providers WHERE id=?",
            (ins_id,),
        ).fetchone()
        if not prov:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Invalid insurance provider."}), 400

        doc_row = conn.execute(
            "SELECT consultation_fee FROM doctors WHERE id=?",
            (doctor_id,),
        ).fetchone()
        if not doc_row:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Doctor not found."}), 404

        fee_before = max(0, int(doc_row["consultation_fee"]))
        pct = max(0, min(100, int(prov["patient_copay_percent"])))
        patient_pay = round(fee_before * pct / 100)
        ins_cover = fee_before - patient_pay

        slot = conn.execute(
            "SELECT * FROM time_slots WHERE id=? AND doctor_id=?",
            (slot_id, doctor_id),
        ).fetchone()
        if not slot:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Invalid time slot for this doctor."}), 400

        if slot["slot_date"] < date.today().isoformat():
            conn.rollback()
            conn.close()
            return jsonify({"error": "Cannot book a slot in the past."}), 400

        if slot["is_booked"]:
            conn.rollback()
            conn.close()
            return jsonify({"error": "This time slot is unavailable or already booked."}), 409

        cur = conn.execute(
            "UPDATE time_slots SET is_booked=1 WHERE id=? AND doctor_id=? AND is_booked=0",
            (slot_id, doctor_id),
        )
        if cur.rowcount != 1:
            conn.rollback()
            conn.close()
            return jsonify({"error": "This time slot was just taken. Please choose another."}), 409

        conn.execute(
            """
            INSERT INTO appointments (
                user_id, doctor_id, slot_id, notes, status,
                insurance_provider_id, fee_before_insurance_aed,
                patient_estimated_pay_aed, insurance_estimated_cover_aed
            ) VALUES (?,?,?,?, 'confirmed', ?, ?, ?, ?)
            """,
            (user_id, doctor_id, slot_id, notes, ins_id, fee_before, patient_pay, ins_cover),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Double booking prevented. Please pick another time."}), 409
    except Exception:
        conn.rollback()
        conn.close()
        raise

    appt = conn.execute(
        """
        SELECT a.id, a.status, a.created_at, a.notes,
               a.fee_before_insurance_aed, a.patient_estimated_pay_aed, a.insurance_estimated_cover_aed,
               ip.name AS insurance_name,
               d.full_name AS doctor_name, s.name AS specialty,
               t.slot_date, t.slot_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN specialties s ON d.specialty_id = s.id
        JOIN time_slots t ON a.slot_id = t.id
        LEFT JOIN insurance_providers ip ON ip.id = a.insurance_provider_id
        WHERE a.user_id=? AND a.slot_id=?
        ORDER BY a.id DESC LIMIT 1
        """,
        (user_id, slot_id),
    ).fetchone()
    conn.close()

    appt_dict = dict(appt) if appt else {}
    try:
        conn_u = get_db()
        prow = conn_u.execute(
            "SELECT full_name, email, phone FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        conn_u.close()
        if prow:
            log_system_activity(
                "patient_booking",
                f"patient_id={user_id} email={prow['email'] or ''} phone={prow['phone'] or ''} "
                f"name={prow['full_name'] or ''} | appt_id={appt_dict.get('id')} "
                f"doctor={appt_dict.get('doctor_name')} {appt_dict.get('slot_date')} {appt_dict.get('slot_time')} "
                f"insurance={appt_dict.get('insurance_name') or ''} "
                f"fee={appt_dict.get('fee_before_insurance_aed')} patient_pay={appt_dict.get('patient_estimated_pay_aed')} "
                f"notes={(appt_dict.get('notes') or '')[:200]}",
            )
    except Exception:
        pass

    return jsonify({"message": "Appointment booked successfully!", "appointment": appt_dict}), 201


@app.route("/api/appointments", methods=["GET"])
@jwt_required()
def get_my_appointments():
    user_id = int(get_jwt_identity())
    conn    = get_db()
    rows    = conn.execute("""
        SELECT a.id, a.status, a.created_at, a.notes,
               a.fee_before_insurance_aed, a.patient_estimated_pay_aed, a.insurance_estimated_cover_aed,
               ip.name AS insurance_name,
               d.full_name AS doctor_name, s.name AS specialty,
               t.slot_date, t.slot_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN specialties s ON d.specialty_id = s.id
        JOIN time_slots t ON a.slot_id = t.id
        LEFT JOIN insurance_providers ip ON ip.id = a.insurance_provider_id
        WHERE a.user_id=?
        ORDER BY t.slot_date DESC, t.slot_time DESC
    """, (user_id,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/appointments/<int:appt_id>/cancel", methods=["PUT"])
@jwt_required()
def cancel_appointment(appt_id):
    user_id = int(get_jwt_identity())
    conn    = get_db()
    appt    = conn.execute(
        "SELECT * FROM appointments WHERE id=? AND user_id=?", (appt_id, user_id)
    ).fetchone()
    if not appt:
        conn.close()
        return jsonify({"error": "Appointment not found."}), 404

    if appt["status"] != "confirmed":
        conn.close()
        return jsonify({"error": "Only confirmed appointments can be cancelled by patients."}), 400

    conn.execute("UPDATE appointments SET status='cancelled' WHERE id=?", (appt_id,))
    conn.execute("UPDATE time_slots SET is_booked=0 WHERE id=?", (appt["slot_id"],))
    conn.commit()
    conn.close()
    log_system_activity(
        "patient_cancel",
        f"user_id={user_id} appt_id={appt_id} slot_id={appt['slot_id']}",
    )
    return jsonify({"message": "Appointment cancelled successfully."})


# ── Admin Endpoints ────────────────────────────────────────────────────────────

def require_admin():
    claims = get_jwt() or {}
    role = claims.get("role") or (claims.get("user_claims") or {}).get("role")
    if role != "admin":
        return jsonify({"error": "Admin access required."}), 403
    return None


@app.route("/api/admin/users", methods=["GET"])
@jwt_required()
def admin_get_users():
    err = require_admin()
    if err: return err
    conn = get_db()
    rows = conn.execute(
        "SELECT id, full_name, email, phone, role, created_at FROM users ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/appointments", methods=["GET"])
@jwt_required()
def admin_get_appointments():
    err = require_admin()
    if err: return err
    conn = get_db()
    rows = conn.execute("""
        SELECT a.id, a.user_id AS patient_id, a.status, a.created_at, a.notes AS booking_notes,
               u.full_name AS patient_name, u.email AS patient_email, u.phone AS patient_phone,
               d.full_name AS doctor_name, d.hospital AS doctor_hospital,
               s.name AS specialty,
               t.slot_date, t.slot_time,
               ip.name AS insurance_name,
               a.fee_before_insurance_aed, a.patient_estimated_pay_aed, a.insurance_estimated_cover_aed
        FROM appointments a
        JOIN users u ON a.user_id = u.id
        JOIN doctors d ON a.doctor_id = d.id
        JOIN specialties s ON d.specialty_id = s.id
        JOIN time_slots t ON a.slot_id = t.id
        LEFT JOIN insurance_providers ip ON ip.id = a.insurance_provider_id
        ORDER BY t.slot_date DESC, t.slot_time DESC
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/activity", methods=["GET"])
@jwt_required()
def admin_get_activity():
    err = require_admin()
    if err:
        return err
    conn = get_db()
    rows = conn.execute(
        """
        SELECT l.id, l.action, l.detail, l.created_at,
               u.full_name AS admin_name, u.email AS admin_email
        FROM admin_activity_log l
        LEFT JOIN users u ON u.id = l.admin_user_id
        ORDER BY l.id DESC
        LIMIT 300
        """
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/doctors", methods=["POST"])
@jwt_required()
def admin_add_doctor():
    err = require_admin()
    if err: return err
    data = request.get_json(silent=True) or {}
    full_name        = sanitize_person_name(data.get("full_name", ""), 100)
    specialty_id     = sanitize_int(data.get("specialty_id", 0), 1)
    bio              = sanitize_string(data.get("bio", ""), 500)
    experience_years = sanitize_int(data.get("experience_years", 5), 0, 60)
    consultation_fee = sanitize_int(data.get("consultation_fee", 250), 0, 99999)
    available_days   = sanitize_string(data.get("available_days", "Mon,Tue,Wed,Thu"), 50)
    hospital         = sanitize_string(data.get("hospital", ""), 120)

    if not full_name or not specialty_id:
        return jsonify({"error": "Doctor name and specialty are required."}), 400

    conn = get_db()
    cur = conn.execute(
        """INSERT INTO doctors
           (full_name, specialty_id, bio, experience_years, consultation_fee, available_days, hospital)
           VALUES (?,?,?,?,?,?,?)""",
        (full_name, specialty_id, bio, experience_years, consultation_fee, available_days, hospital),
    )
    new_id = cur.lastrowid
    seed_slots_for_doctor(conn, new_id, available_days)
    conn.commit()
    conn.close()
    log_admin_action("doctor_add", f"id={new_id} name={full_name}")
    return jsonify({"message": f"Doctor {full_name} added successfully.", "doctor_id": new_id}), 201


@app.route("/api/admin/doctors/<int:doctor_id>", methods=["PUT"])
@jwt_required()
def admin_update_doctor(doctor_id):
    err = require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    full_name = sanitize_person_name(data.get("full_name", ""), 100)
    specialty_id = sanitize_int(data.get("specialty_id", 0), 1)
    bio = sanitize_string(data.get("bio", ""), 500)
    experience_years = sanitize_int(data.get("experience_years", 5), 0, 60)
    consultation_fee = sanitize_int(data.get("consultation_fee", 250), 0, 99999)
    available_days = sanitize_string(data.get("available_days", "Mon,Tue,Wed,Thu"), 50)
    hospital = sanitize_string(data.get("hospital", ""), 120)
    rating = data.get("rating")
    try:
        rating_val = float(rating) if rating is not None else None
    except (TypeError, ValueError):
        rating_val = None

    if not full_name or not specialty_id:
        return jsonify({"error": "Doctor name and specialty are required."}), 400

    conn = get_db()
    row = conn.execute("SELECT id FROM doctors WHERE id=?", (doctor_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Doctor not found."}), 404

    if rating_val is not None:
        rating_val = max(0.0, min(5.0, rating_val))
        conn.execute(
            """UPDATE doctors SET full_name=?, specialty_id=?, bio=?, experience_years=?,
               consultation_fee=?, available_days=?, hospital=?, rating=? WHERE id=?""",
            (
                full_name,
                specialty_id,
                bio,
                experience_years,
                consultation_fee,
                available_days,
                hospital,
                rating_val,
                doctor_id,
            ),
        )
    else:
        conn.execute(
            """UPDATE doctors SET full_name=?, specialty_id=?, bio=?, experience_years=?,
               consultation_fee=?, available_days=?, hospital=? WHERE id=?""",
            (
                full_name,
                specialty_id,
                bio,
                experience_years,
                consultation_fee,
                available_days,
                hospital,
                doctor_id,
            ),
        )
    conn.commit()
    conn.close()
    log_admin_action("doctor_update", f"id={doctor_id} name={full_name}")
    return jsonify({"message": "Doctor updated successfully."})


@app.route("/api/admin/doctors/<int:doctor_id>", methods=["DELETE"])
@jwt_required()
def admin_delete_doctor(doctor_id):
    err = require_admin()
    if err:
        return err
    conn = get_db()
    conn.execute("DELETE FROM appointments WHERE doctor_id=?", (doctor_id,))
    conn.execute("DELETE FROM time_slots WHERE doctor_id=?", (doctor_id,))
    conn.execute("DELETE FROM doctors WHERE id=?", (doctor_id,))
    conn.commit()
    conn.close()
    log_admin_action("doctor_delete", f"id={doctor_id}")
    return jsonify({"message": "Doctor removed successfully."})


@app.route("/api/admin/doctors/<int:doctor_id>/slots", methods=["GET"])
@jwt_required()
def admin_list_doctor_slots(doctor_id):
    err = require_admin()
    if err:
        return err
    slot_date = validate_iso_date(request.args.get("date", ""))
    conn = get_db()
    if not conn.execute("SELECT 1 FROM doctors WHERE id=?", (doctor_id,)).fetchone():
        conn.close()
        return jsonify({"error": "Doctor not found."}), 404
    if slot_date:
        rows = conn.execute(
            """
            SELECT t.id, t.slot_date, t.slot_time, t.is_booked,
                   a.id AS appointment_id, a.status AS appointment_status,
                   a.user_id AS patient_id,
                   u.full_name AS patient_name, u.email AS patient_email, u.phone AS patient_phone,
                   a.notes AS booking_notes
            FROM time_slots t
            LEFT JOIN appointments a ON a.slot_id = t.id AND a.status = 'confirmed'
            LEFT JOIN users u ON u.id = a.user_id
            WHERE t.doctor_id = ? AND t.slot_date = ?
            ORDER BY t.slot_time
            """,
            (doctor_id, slot_date),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT t.id, t.slot_date, t.slot_time, t.is_booked,
                   a.id AS appointment_id, a.status AS appointment_status,
                   a.user_id AS patient_id,
                   u.full_name AS patient_name, u.email AS patient_email, u.phone AS patient_phone,
                   a.notes AS booking_notes
            FROM time_slots t
            LEFT JOIN appointments a ON a.slot_id = t.id AND a.status = 'confirmed'
            LEFT JOIN users u ON u.id = a.user_id
            WHERE t.doctor_id = ? AND t.slot_date >= date('now')
            ORDER BY t.slot_date, t.slot_time
            LIMIT 500
            """,
            (doctor_id,),
        ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/doctors/<int:doctor_id>/slots", methods=["POST"])
@jwt_required()
def admin_add_slot(doctor_id):
    err = require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    slot_date = validate_iso_date(data.get("slot_date", ""))
    slot_time = sanitize_string(data.get("slot_time", ""), 8)
    if not slot_date or not slot_time or not re.match(r"^\d{2}:\d{2}$", slot_time):
        return jsonify({"error": "slot_date (YYYY-MM-DD) and slot_time (HH:MM) are required."}), 400
    if slot_date < date.today().isoformat():
        return jsonify({"error": "Cannot add slots in the past."}), 400

    conn = get_db()
    if not conn.execute("SELECT 1 FROM doctors WHERE id=?", (doctor_id,)).fetchone():
        conn.close()
        return jsonify({"error": "Doctor not found."}), 404
    try:
        cur = conn.execute(
            "INSERT INTO time_slots (doctor_id, slot_date, slot_time, is_booked) VALUES (?,?,?,0)",
            (doctor_id, slot_date, slot_time),
        )
        sid = cur.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        conn.close()
        return jsonify({"error": "That slot already exists for this doctor."}), 409
    conn.close()
    log_admin_action("slot_add", f"doctor_id={doctor_id} {slot_date} {slot_time}")
    return jsonify({"message": "Slot added.", "slot_id": sid}), 201


@app.route("/api/admin/slots/<int:slot_id>", methods=["DELETE"])
@jwt_required()
def admin_delete_slot(slot_id):
    err = require_admin()
    if err:
        return err
    conn = get_db()
    row = conn.execute(
        """
        SELECT t.id, t.is_booked, a.id AS appt_id, a.status
        FROM time_slots t
        LEFT JOIN appointments a ON a.slot_id = t.id AND a.status = 'confirmed'
        WHERE t.id = ?
        """,
        (slot_id,),
    ).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Slot not found."}), 404
    if row["appt_id"]:
        conn.close()
        return jsonify({"error": "Cannot delete a slot with an active booking. Cancel the appointment first."}), 409
    conn.execute("DELETE FROM time_slots WHERE id=?", (slot_id,))
    conn.commit()
    conn.close()
    log_admin_action("slot_delete", f"slot_id={slot_id}")
    return jsonify({"message": "Slot removed."})


@app.route("/api/admin/appointments/<int:appt_id>/status", methods=["PUT"])
@jwt_required()
def admin_update_appointment_status(appt_id):
    err = require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    status = sanitize_string(data.get("status", ""), 20)
    if status not in ("confirmed", "completed", "cancelled"):
        return jsonify({"error": "Invalid status."}), 400
    conn = get_db()
    appt = conn.execute("SELECT status, slot_id FROM appointments WHERE id=?", (appt_id,)).fetchone()
    if not appt:
        conn.close()
        return jsonify({"error": "Appointment not found."}), 404
    prev = appt["status"]
    conn.execute("UPDATE appointments SET status=? WHERE id=?", (status, appt_id))
    if status == "cancelled" and prev == "confirmed":
        conn.execute("UPDATE time_slots SET is_booked=0 WHERE id=?", (appt["slot_id"],))
    conn.commit()
    conn.close()
    log_admin_action("appointment_status", f"appt_id={appt_id} -> {status}")
    return jsonify({"message": f"Appointment status updated to {status}."})


# ── Entry Point ────────────────────────────────────────────────────────────────

# Always initialize the database (works on Railway and locally)
init_db()

if __name__ == "__main__":
    # Railway provides a PORT environment variable — fall back to 5000 locally
    port = int(os.environ.get("PORT", 5000))
    print(f"[SehaLink] Server running on port {port}")
    app.run(debug=False, host="0.0.0.0", port=port)
