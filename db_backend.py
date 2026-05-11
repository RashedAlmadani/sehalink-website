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
    validate_password,
    validate_iso_date,
    revoke_jti,
)
import importlib, ai_backend as _ai_mod
importlib.reload(_ai_mod)
from ai_backend import ai_blueprint

# ── App Setup ──────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder=".", static_url_path="")

# Use environment variable for secret key in production (Railway sets this automatically)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "sehalink-flask-secret-key-change-in-production")

limiter, jwt = init_security(app)
app.register_blueprint(ai_blueprint)

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

# ── Database Helpers ───────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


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


def seed_slots_for_doctor(conn, doctor_id: int, available_days: str, days_ahead: int = 56):
    """Insert recurring time slots from today+1 for weekdays in available_days."""
    c = conn.cursor()
    allowed = _parse_available_days(available_days or "")
    times_a = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
    times_b = ["13:00", "13:30", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30"]
    times = times_a if doctor_id % 2 == 1 else times_b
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
            consultation_fee INTEGER DEFAULT 50,
            available_days TEXT DEFAULT 'Mon,Tue,Wed,Thu',
            image_url TEXT DEFAULT '',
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

    # Seed doctors if empty
    if c.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0:
        doctors = [
            # General Practice (id=1)
            ("Dr. Sarah Mitchell",      1, "Experienced GP with 12 years in family medicine and preventive care.",           4.8, 12, 40),
            ("Dr. Aisha Karimi",        1, "GP with special interest in preventive medicine, nutrition, and chronic disease.", 4.7,  6, 40),
            ("Dr. Thomas Reid",         1, "Family physician with a warm approach to all ages, from infants to seniors.",     4.6,  9, 45),
            # Cardiology (id=2)
            ("Dr. James Thornton",      2, "Cardiologist specializing in heart failure, arrhythmia, and echocardiography.",   4.9, 18, 120),
            ("Dr. Ryan O'Brien",        2, "Interventional cardiologist with expertise in stent procedures and angioplasty.", 4.9, 20, 130),
            ("Dr. Priya Nair",          2, "Cardiologist focused on women's heart health and preventive cardiology.",         4.8, 11, 115),
            # Dermatology (id=3)
            ("Dr. Layla Hassan",        3, "Dermatologist focused on acne, eczema, psoriasis, and cosmetic treatments.",      4.7,  8,  80),
            ("Dr. Lina Moreau",         3, "Dermatologist specializing in skin cancer detection, moles, and biopsies.",       4.8, 12,  85),
            ("Dr. Carlos Vega",         3, "Cosmetic dermatologist offering laser therapy, fillers, and anti-aging care.",    4.6,  7,  90),
            # Neurology (id=4)
            ("Dr. Omar Al-Rashid",      4, "Neurologist with expertise in migraines, epilepsy, and stroke management.",       4.8, 15, 110),
            ("Dr. Sophie Laurent",      4, "Neurologist specializing in multiple sclerosis and neurodegenerative diseases.",  4.7, 10, 115),
            # Pediatrics (id=5)
            ("Dr. Emily Clarke",        5, "Pediatrician passionate about child development, vaccines, and wellness.",        4.9, 10,  60),
            ("Dr. Amara Diallo",        5, "Pediatrician with expertise in childhood asthma, allergies, and nutrition.",      4.8,  8,  65),
            ("Dr. Ben Hartley",         5, "Neonatologist and pediatrician specializing in newborn and infant care.",         4.7, 13,  70),
            # Orthopedics (id=6)
            ("Dr. Khalid Mansour",      6, "Orthopedic surgeon specializing in sports injuries, ACL repair, and fractures.",  4.7, 14, 100),
            ("Dr. Elena Popescu",       6, "Orthopedic specialist in joint replacement, hip and knee surgery.",               4.8, 17, 110),
            # Ophthalmology (id=7)
            ("Dr. Nora Stevenson",      7, "Ophthalmologist offering full eye exams, cataract evaluation, and referrals.",    4.6,  9,  70),
            ("Dr. Tariq Al-Farsi",      7, "Ophthalmologist specializing in glaucoma, retinal disorders, and LASIK.",         4.8, 14,  80),
            # Gynecology (id=8)
            ("Dr. Fatima Al-Zahra",     8, "Gynecologist with a focus on prenatal care, fertility, and reproductive health.",  4.9, 11,  90),
            ("Dr. Claire Dubois",       8, "Gynecologist specializing in menopause, PCOS, and minimally invasive surgery.",   4.7,  9,  85),
            # Psychiatry (id=9)
            ("Dr. Daniel Brooks",       9, "Psychiatrist specializing in anxiety, depression, PTSD, and trauma therapy.",     4.8, 13,  95),
            ("Dr. Mia Johansson",       9, "Psychiatrist focused on cognitive behavioral therapy and mood disorders.",         4.7,  8,  90),
            # Dentistry (id=10)
            ("Dr. Yusuf Al-Amin",      10, "Dentist offering general, cosmetic, pediatric dentistry, and implants.",          4.7,  7,  55),
            ("Dr. Rachel Kim",         10, "Orthodontist specializing in braces, Invisalign, and bite correction.",            4.8, 10,  75),
            # ENT (id=11)
            ("Dr. Hana Petrov",        11, "ENT specialist treating chronic sinusitis, tonsillitis, and hearing loss.",       4.6, 10,  75),
            ("Dr. Samuel Osei",        11, "ENT surgeon with expertise in sleep apnea, snoring, and nasal surgery.",          4.7, 12,  80),
            # Endocrinology (id=12)
            ("Dr. Marcus Webb",        12, "Endocrinologist managing diabetes, thyroid disorders, and hormonal imbalances.",   4.8, 16, 105),
            ("Dr. Leila Ahmadi",       12, "Endocrinologist specializing in adrenal disorders, obesity, and metabolism.",     4.7, 11, 100),
            # Urology (id=13)
            ("Dr. Hassan Al-Turki",    13, "Urologist specializing in kidney stones, prostate health, and bladder disorders.", 4.7, 14,  95),
            ("Dr. Ivan Petrov",        13, "Urologist with expertise in male infertility and minimally invasive surgery.",    4.6, 10,  90),
            # Gastroenterology (id=14)
            ("Dr. Mei Lin",            14, "Gastroenterologist specializing in IBS, Crohn's disease, and colonoscopy.",       4.8, 12, 110),
            ("Dr. Andre Martin",       14, "Gastroenterologist focused on liver disease, hepatitis, and endoscopy.",          4.7,  9, 105),
            # Pulmonology (id=15)
            ("Dr. Fatou Diop",         15, "Pulmonologist treating asthma, COPD, and chronic respiratory conditions.",        4.7, 11,  95),
            ("Dr. George Papadakis",   15, "Pulmonologist specializing in sleep disorders, lung cancer, and bronchoscopy.",   4.8, 15, 100),
            # Rheumatology (id=16)
            ("Dr. Ingrid Holm",        16, "Rheumatologist treating rheumatoid arthritis, lupus, and autoimmune disorders.",  4.8, 13, 100),
            # Oncology (id=17)
            ("Dr. Victor Okafor",      17, "Oncologist specializing in breast, lung, and colorectal cancer treatment.",       4.9, 20, 150),
            ("Dr. Nina Schulz",        17, "Oncologist focused on hematologic malignancies and targeted therapy.",            4.8, 16, 145),
            # Nephrology (id=18)
            ("Dr. Rania Khalil",       18, "Nephrologist managing chronic kidney disease, dialysis, and hypertension.",       4.7, 12, 105),
            # Hematology (id=19)
            ("Dr. Kofi Mensah",        19, "Hematologist specializing in anemia, clotting disorders, and blood cancers.",     4.8, 14, 110),
            # Radiology (id=20)
            ("Dr. Yuki Tanaka",        20, "Radiologist specializing in MRI, CT scans, and interventional radiology.",        4.7, 11,  80),
        ]
        for d in doctors:
            c.execute(
                """INSERT INTO doctors
                   (full_name, specialty_id, bio, rating, experience_years, consultation_fee)
                   VALUES (?,?,?,?,?,?)""",
                d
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

@app.route("/api/register", methods=["POST"])
@limiter.limit("10 per hour")
def register():
    data = request.get_json(silent=True) or {}
    full_name = sanitize_string(data.get("full_name", ""), 100)
    email     = sanitize_email(data.get("email", ""))
    password  = data.get("password", "")
    phone     = sanitize_string(data.get("phone", ""), 20)

    if not full_name or not email or not password:
        return jsonify({"error": "Full name, email, and password are required."}), 400

    valid, msg = validate_password(password)
    if not valid:
        return jsonify({"error": msg}), 400

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (full_name, email, password_hash, phone) VALUES (?,?,?,?)",
            (full_name, email, pw_hash, phone)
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
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    conn.close()

    if not user or not bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        return jsonify({"error": "Invalid email or password."}), 401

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
        query += " AND (d.full_name LIKE ? OR s.name LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]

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
    end = (date.today() + timedelta(days=90)).isoformat()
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

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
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
            "INSERT INTO appointments (user_id, doctor_id, slot_id, notes, status) VALUES (?,?,?,?, 'confirmed')",
            (user_id, doctor_id, slot_id, notes),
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
               d.full_name AS doctor_name, s.name AS specialty,
               t.slot_date, t.slot_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN specialties s ON d.specialty_id = s.id
        JOIN time_slots t ON a.slot_id = t.id
        WHERE a.user_id=? AND a.slot_id=?
        ORDER BY a.id DESC LIMIT 1
        """,
        (user_id, slot_id),
    ).fetchone()
    conn.close()

    return jsonify({"message": "Appointment booked successfully!", "appointment": dict(appt)}), 201


@app.route("/api/appointments", methods=["GET"])
@jwt_required()
def get_my_appointments():
    user_id = int(get_jwt_identity())
    conn    = get_db()
    rows    = conn.execute("""
        SELECT a.id, a.status, a.created_at, a.notes,
               d.full_name AS doctor_name, s.name AS specialty,
               t.slot_date, t.slot_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN specialties s ON d.specialty_id = s.id
        JOIN time_slots t ON a.slot_id = t.id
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
    return jsonify({"message": "Appointment cancelled successfully."})


# ── Admin Endpoints ────────────────────────────────────────────────────────────

def require_admin():
    claims = get_jwt()
    if claims.get("role") != "admin":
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
        SELECT a.id, a.status, a.created_at, a.notes,
               u.full_name AS patient_name, u.email AS patient_email,
               d.full_name AS doctor_name, s.name AS specialty,
               t.slot_date, t.slot_time
        FROM appointments a
        JOIN users u ON a.user_id = u.id
        JOIN doctors d ON a.doctor_id = d.id
        JOIN specialties s ON d.specialty_id = s.id
        JOIN time_slots t ON a.slot_id = t.id
        ORDER BY t.slot_date DESC
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/doctors", methods=["POST"])
@jwt_required()
def admin_add_doctor():
    err = require_admin()
    if err: return err
    data = request.get_json(silent=True) or {}
    full_name        = sanitize_string(data.get("full_name", ""), 100)
    specialty_id     = sanitize_int(data.get("specialty_id", 0), 1)
    bio              = sanitize_string(data.get("bio", ""), 500)
    experience_years = sanitize_int(data.get("experience_years", 5), 0, 60)
    consultation_fee = sanitize_int(data.get("consultation_fee", 50), 0, 9999)
    available_days   = sanitize_string(data.get("available_days", "Mon,Tue,Wed,Thu"), 50)

    if not full_name or not specialty_id:
        return jsonify({"error": "Doctor name and specialty are required."}), 400

    conn = get_db()
    cur = conn.execute(
        """INSERT INTO doctors
           (full_name, specialty_id, bio, experience_years, consultation_fee, available_days)
           VALUES (?,?,?,?,?,?)""",
        (full_name, specialty_id, bio, experience_years, consultation_fee, available_days),
    )
    new_id = cur.lastrowid
    seed_slots_for_doctor(conn, new_id, available_days)
    conn.commit()
    conn.close()
    return jsonify({"message": f"Doctor {full_name} added successfully.", "doctor_id": new_id}), 201


@app.route("/api/admin/doctors/<int:doctor_id>", methods=["PUT"])
@jwt_required()
def admin_update_doctor(doctor_id):
    err = require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    full_name = sanitize_string(data.get("full_name", ""), 100)
    specialty_id = sanitize_int(data.get("specialty_id", 0), 1)
    bio = sanitize_string(data.get("bio", ""), 500)
    experience_years = sanitize_int(data.get("experience_years", 5), 0, 60)
    consultation_fee = sanitize_int(data.get("consultation_fee", 50), 0, 9999)
    available_days = sanitize_string(data.get("available_days", "Mon,Tue,Wed,Thu"), 50)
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
               consultation_fee=?, available_days=?, rating=? WHERE id=?""",
            (
                full_name,
                specialty_id,
                bio,
                experience_years,
                consultation_fee,
                available_days,
                rating_val,
                doctor_id,
            ),
        )
    else:
        conn.execute(
            """UPDATE doctors SET full_name=?, specialty_id=?, bio=?, experience_years=?,
               consultation_fee=?, available_days=? WHERE id=?""",
            (
                full_name,
                specialty_id,
                bio,
                experience_years,
                consultation_fee,
                available_days,
                doctor_id,
            ),
        )
    conn.commit()
    conn.close()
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
                   a.id AS appointment_id, a.status AS appointment_status
            FROM time_slots t
            LEFT JOIN appointments a ON a.slot_id = t.id AND a.status = 'confirmed'
            WHERE t.doctor_id = ? AND t.slot_date = ?
            ORDER BY t.slot_time
            """,
            (doctor_id, slot_date),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT t.id, t.slot_date, t.slot_time, t.is_booked,
                   a.id AS appointment_id, a.status AS appointment_status
            FROM time_slots t
            LEFT JOIN appointments a ON a.slot_id = t.id AND a.status = 'confirmed'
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
    return jsonify({"message": f"Appointment status updated to {status}."})


# ── Entry Point ────────────────────────────────────────────────────────────────

# Always initialize the database (works on Railway and locally)
init_db()

if __name__ == "__main__":
    # Railway provides a PORT environment variable — fall back to 5000 locally
    port = int(os.environ.get("PORT", 5000))
    print(f"[SehaLink] Server running on port {port}")
    app.run(debug=False, host="0.0.0.0", port=port)
