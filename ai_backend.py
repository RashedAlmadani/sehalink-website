"""
ai_backend.py — SehaLink AI Health Assistant
---------------------------------------------
Triage-style guidance: suggests specialties and example doctors, never diagnoses,
flags emergency symptoms, and stores chat in SQLite when possible.
"""

import os
import re
import sqlite3
from flask import Blueprint, request, jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity

ai_blueprint = Blueprint("ai", __name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

sessions: dict = {}

SYMPTOM_MAP = {
    "Cardiology": [
        "chest pain", "chest tightness", "heart", "palpitation", "shortness of breath",
        "breathless", "irregular heartbeat", "high blood pressure", "hypertension",
        "angina", "fainting", "swollen legs", "rapid heartbeat",
        "slow heartbeat", "arrhythmia", "cholesterol", "cardiac",
    ],
    "Neurology": [
        "headache", "migraine", "seizure", "epilepsy", "numbness", "tingling",
        "stroke", "memory loss", "forgetfulness", "tremor", "shaking", "dizziness",
        "vertigo", "confusion", "brain", "nerve pain", "weakness in limbs",
        "difficulty speaking", "double vision", "balance problems", "parkinson",
        "multiple sclerosis", "ms",
    ],
    "Ophthalmology": [
        "eye pain", "red eye", "blurry vision", "vision loss", "floaters",
        "flashes of light", "eye discharge", "watery eyes", "dry eyes",
        "itchy eyes", "swollen eyelid", "cataract", "glaucoma", "eye infection",
        "blur", "vision", "glasses", "contact lens",
    ],
    "Dermatology": [
        "rash", "acne", "pimples", "skin", "eczema", "psoriasis", "itching",
        "hives", "mole", "wart", "dry skin", "hair loss", "nail", "fungal",
        "sunburn", "skin cancer", "discoloration", "dark spots", "dandruff",
        "blemish", "scar", "dermatitis",
    ],
    "Orthopedics": [
        "back pain", "knee pain", "joint pain", "bone", "fracture", "sprain",
        "muscle pain", "shoulder pain", "hip pain", "neck pain", "arthritis",
        "sports injury", "swollen joint", "stiffness", "ankle pain", "wrist pain",
        "elbow pain", "tendon", "ligament", "scoliosis", "posture", "spine", "disc",
    ],
    "Gastroenterology": [
        "stomach pain", "abdominal pain", "bloating", "diarrhea", "constipation",
        "nausea", "vomiting", "heartburn", "acid reflux", "indigestion",
        "blood in stool", "black stool", "stomach cramps", "ibs", "crohn",
        "colitis", "liver", "jaundice", "yellow skin", "gallbladder", "ulcer",
        "stomach ache", "gut",
    ],
    "Pulmonology": [
        "cough", "chronic cough", "wheezing", "asthma", "copd", "lung",
        "breathing difficulty", "chest congestion", "phlegm", "mucus",
        "coughing blood", "sleep apnea", "snoring", "bronchitis",
        "pneumonia", "tuberculosis", "oxygen", "respiratory",
    ],
    "ENT": [
        "ear pain", "earache", "hearing loss", "ringing in ears", "tinnitus",
        "sore throat", "throat pain", "nasal congestion", "runny nose",
        "sinusitis", "sinus", "nosebleed", "sneezing", "loss of smell",
        "loss of taste", "hoarse voice", "difficulty swallowing", "tonsils",
        "ear infection", "blocked ear", "ear", "nose", "throat",
    ],
    "Endocrinology": [
        "diabetes", "blood sugar", "thyroid", "weight gain", "weight loss",
        "hormones", "adrenal", "pituitary", "excessive thirst",
        "frequent urination", "hair thinning", "cold intolerance",
        "heat intolerance", "sweating", "metabolism", "insulin", "cortisol",
    ],
    "Psychiatry": [
        "anxiety", "depression", "stress", "panic attack", "mood swings",
        "insomnia", "sleep problems", "mental health", "ptsd", "trauma",
        "obsessive", "ocd", "phobia", "hallucination", "bipolar",
        "eating disorder", "addiction", "burnout",
        "emotional", "crying", "hopeless", "worthless", "sad", "lonely",
    ],
    "Gynecology": [
        "period", "menstrual", "irregular period", "pelvic pain", "pregnancy",
        "fertility", "ovarian", "uterus", "vaginal discharge", "menopause",
        "pcos", "endometriosis", "breast pain", "breastfeeding", "contraception",
        "cervical", "pregnant",
    ],
    "Pediatrics": [
        "child", "baby", "infant", "toddler", "kid", "newborn",
        "vaccination", "growth", "development", "childhood", "pediatric",
        "my son", "my daughter", "my child", "my baby", "my kid",
    ],
    "Urology": [
        "urinary", "urine", "frequent urination", "painful urination", "kidney stone",
        "prostate", "bladder", "blood in urine", "urinary tract infection", "uti",
        "incontinence", "erectile dysfunction", "testicular pain",
    ],
    "Rheumatology": [
        "lupus", "rheumatoid", "autoimmune", "joint swelling", "morning stiffness",
        "fibromyalgia", "gout", "inflammation", "vasculitis", "sjogren",
        "ankylosing", "swollen fingers",
    ],
    "Oncology": [
        "cancer", "tumor", "lump", "mass", "chemotherapy", "radiation",
        "malignant", "biopsy", "metastasis", "lymphoma", "leukemia",
    ],
    "Nephrology": [
        "kidney", "renal", "dialysis", "kidney failure", "kidney disease",
        "protein in urine", "swollen ankles", "high creatinine",
    ],
    "Hematology": [
        "anemia", "low blood count", "bleeding disorder", "clotting", "bruising easily",
        "blood disorder", "sickle cell", "thalassemia", "hemophilia",
    ],
    "Dentistry": [
        "tooth", "teeth", "toothache", "gum", "cavity", "dental", "braces",
        "wisdom tooth", "jaw pain", "mouth sore", "bleeding gums", "bad breath",
        "root canal", "crown", "dental pain",
    ],
    "General Practice": [
        "fever", "cold", "flu", "general checkup", "checkup", "not sure",
        "general", "routine", "prescription", "referral", "sick", "not feeling well",
        "tired", "fatigue", "infection", "blood test",
    ],
    "Radiology": [
        "mri", "ct scan", "x-ray", "ultrasound", "imaging", "scan", "x ray",
    ],
}

# (pattern or phrase substring, urgency_reply_snippet) — not exhaustive; conservative bias to safety
RED_FLAG_PATTERNS = [
    (
        r"\b(chest pain|crushing chest|pain radiating to arm|jaw pain|can't breathe|cannot breathe|"
        r"severe shortness of breath|heart attack)\b",
        "**Possible emergency:** New or severe chest pain, trouble breathing, or pain spreading to the arm, neck, or jaw "
        "can be serious. **Call emergency services (e.g. 911 / your local emergency number) or go to the nearest ER now** "
        "if symptoms are severe, sudden, or worsening. This assistant **cannot** tell you if it is a heart attack.\n\n"
        "After urgent care is addressed, **Cardiology** is the usual specialty for follow-up heart concerns.",
    ),
    (
        r"\b(stroke|facial droop|slurred speech|sudden weakness on one side|worst headache of my life|"
        r"thunderclap headache|loss of consciousness|seizure)\b",
        "**Possible emergency:** Stroke symptoms or sudden severe neurological changes need **immediate** emergency care. "
        "**Call emergency services now.**\n\n"
        "Later follow-up may involve **Neurology** or emergency medicine.",
    ),
    (
        r"\b(suicid|kill myself|end my life|want to die|self harm|self-harm)\b",
        "**If you are in immediate danger:** contact local emergency services or a crisis line right away. "
        "You deserve support — **Psychiatry** or crisis services can help; this chat is not a substitute for emergency care.",
    ),
    (
        r"\b(coughing blood|vomit blood|black stool|blood in stool|severe abdominal pain)\b",
        "**Possible emergency:** Heavy bleeding or severe unrelenting abdominal pain should be assessed **urgently in person**. "
        "Consider **Emergency / General Practice** now, then **Gastroenterology** or other specialty as advised by clinicians.",
    ),
]

WEBSITE_HELP = [
    (["how do i book", "how to book", "book appointment", "make appointment", "schedule appointment"],
     "To book: open **Meet Our Specialists**, choose a doctor, pick a **date** on the calendar, then an **available** time, and confirm. You need to be logged in first."),
    (["my appointments", "view appointments", "see my appointments", "appointment history", "past appointments", "upcoming appointments"],
     "Click your profile menu and **My Appointments** (or use the footer link) while logged in."),
    (["how do i login", "how to login", "how to log in", "can't login", "cannot login"],
     "Use **Log In** at the top, enter your email and password. Password reset is not built into this demo yet — contact support if you are locked out."),
    (["forgot password", "reset password"],
     "Password self-reset is not enabled in this demo. Please contact your clinic administrator or support for help."),
    (["how do i sign up", "how to sign up", "how to register", "create an account", "new account", "how do i register"],
     "Open **register.html** (Sign Up): step 1 is email and password; step 2 asks for Emirates ID, name, phone, and optional date of birth. You will be redirected home logged in."),
    (["find a doctor", "search doctor", "how to find", "browse doctors", "look for doctor"],
     "Use the **Meet Our Specialists** section with search and filters, or ask me about symptoms for a specialty hint."),
    (["specialties", "specialty", "what specialties", "available specialties", "medical fields"],
     "Browse **Find the Right Specialist** — each card filters the doctor list."),
    (["time slot", "available times", "when is available", "pick a time", "choose time"],
     "After choosing a doctor, select a **date**; only **free** (non-grey) times can be booked."),
    (["how much", "fee", "price", "cost", "consultation fee", "how expensive", "aed", "dirham"],
     "Consultation fees are shown in **UAE Dirhams (AED)** on each doctor card; use the sort menu for lowest or highest fee."),
    (["cancel appointment", "cancel booking", "reschedule"],
     "**My Appointments** lets you cancel confirmed visits; pick a new slot to reschedule."),
    (["contact", "support", "help", "reach you", "get in touch"],
     "Use **Contact Us** in the footer for platform questions."),
    (["admin", "admin panel", "manage doctors", "admin access"],
     "Staff can use **admin.html** with an admin account."),
    (["what is sehalink", "about sehalink", "what does sehalink do", "tell me about"],
     "SehaLink is a UAE-focused healthcare booking demo: **Dubai hospital-affiliated doctors**, **AED** fees on cards, calendar booking, and **My Appointments** after login."),
]

FOLLOWUP_QUESTIONS = [
    ("duration", "Roughly when did this start (today, this week, or longer)?"),
    ("severity", "How intense is it right now — mild, moderate, or severe? (You can also use 1–10 if that helps.)"),
    ("other", "Any other symptoms (fever, dizziness, nausea, etc.), or say **none**."),
]

# Short, non-diagnostic visit-prep hints shown in the final summary (UAE-oriented demo).
SPECIALTY_VISIT_PREP = {
    "Cardiology": "For the visit, note any chest tightness with exertion, palpitations, or ankle swelling.",
    "Neurology": "Note whether symptoms are constant or come-and-go, and any vision or speech changes.",
    "Endocrinology": "If relevant, bring recent glucose readings or lab results and a medication list.",
    "Pulmonology": "Mention triggers (exercise, dust, lying flat) and any wheeze or night-time cough.",
    "Gastroenterology": "Note foods that worsen symptoms and any recent travel or new medications.",
    "Orthopedics": "Mention how the injury happened and whether weight-bearing is painful.",
    "Psychiatry": "You can write down sleep, appetite, and mood patterns for the last 1–2 weeks.",
    "Pediatrics": "Bring growth records or vaccination card if you have them.",
    "Dermatology": "Photos of a changing rash (dated) can help the clinician review progression.",
}


def _optional_user_id():
    try:
        verify_jwt_in_request(optional=True)
        uid = get_jwt_identity()
        return int(uid) if uid is not None else None
    except Exception:
        return None


def _save_chat_row(user_id, session_id: str, role: str, content: str):
    if not session_id or not content:
        return
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO ai_chat_messages (user_id, session_id, role, content) VALUES (?,?,?,?)",
            (user_id, session_id[:128], role, content[:4000]),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def _doctors_for_specialty(specialty_name: str) -> list[str]:
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT d.full_name, IFNULL(d.hospital, '') AS hospital FROM doctors d
            JOIN specialties s ON s.id = d.specialty_id
            WHERE s.name = ?
            ORDER BY d.rating DESC
            LIMIT 4
            """,
            (specialty_name,),
        ).fetchall()
        conn.close()
        out = []
        for r in rows:
            h = (r["hospital"] or "").strip()
            out.append(f"{r['full_name']} ({h})" if h else r["full_name"])
        return out
    except Exception:
        return []


def _recent_user_blob(session_id: str, limit: int = 8) -> str:
    """Recent user lines from DB for this thread (same session_id)."""
    try:
        conn = sqlite3.connect(DB_PATH)
        rows = conn.execute(
            """
            SELECT content FROM ai_chat_messages
            WHERE session_id=? AND role='user'
            ORDER BY id DESC LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()
        conn.close()
        return " ".join(r[0] for r in reversed(rows) if r[0])
    except Exception:
        return ""


def detect_specialist(text: str):
    text_lower = text.lower()
    scores = {}
    for specialty, keywords in SYMPTOM_MAP.items():
        score = 0
        for kw in keywords:
            if kw in text_lower:
                score += 2 if len(kw) >= 8 else 1
        if score > 0:
            scores[specialty] = score
    if not scores:
        return None
    return max(scores, key=scores.get)


def detect_red_flags(text: str) -> str | None:
    tl = text.lower()
    for pattern, msg in RED_FLAG_PATTERNS:
        if re.search(pattern, tl, re.I):
            return msg
    return None


def detect_website_help(text: str):
    text_lower = " " + text.lower() + " "
    for triggers, response in WEBSITE_HELP:
        for t in triggers:
            padded = " " + t + " "
            if padded in text_lower or text_lower.strip().endswith(" " + t):
                return response
    return None


def new_session():
    return {
        "stage": "initial",
        "initial_message": "",
        "specialist": None,
        "answers": {},
        "followup_index": 0,
        "red_flag_note": None,
    }


def get_session(session_id: str):
    if session_id not in sessions:
        sessions[session_id] = new_session()
    return sessions[session_id]


def reset_session(session_id: str):
    sessions[session_id] = new_session()


def build_final_recommendation(session: dict) -> dict:
    specialist = session["specialist"]
    duration = session["answers"].get("duration", "")
    severity_raw = session["answers"].get("severity", "")
    other = session["answers"].get("other", "")
    red = session.get("red_flag_note") or ""

    parts = []
    if red:
        parts.append(red)

    sev_num = None
    for word in str(severity_raw).split():
        if word.isdigit():
            sev_num = int(word)
            break
    if sev_num is not None and sev_num >= 8:
        parts.append("Because you rated this as **very severe**, please prioritize **in-person or urgent** care if anything feels unstable.")
    elif sev_num is not None and sev_num >= 5:
        parts.append("Given moderate–high intensity, booking **soon** (today or tomorrow if you can) is reasonable.")

    if duration:
        parts.append(f"You mentioned timing: **{duration}** — share that with the clinician; it helps triage.")

    if other and str(other).lower() not in ["no", "none", "nothing", "nope", "no other", "n/a", "na", ""]:
        parts.append(f"Also mention: **{other}**.")

    doctors = _doctors_for_specialty(specialist)
    doc_line = ""
    if doctors:
        doc_line = f" Examples on SehaLink: **{', '.join(doctors)}** — browse the **{specialist}** filter to compare profiles."

    prep = SPECIALTY_VISIT_PREP.get(specialist)
    prep_line = f"\n\n**Before your visit:** {prep}" if prep else ""

    disclaimer = (
        "\n\n**Important:** I am **not** a doctor and this is **not** a diagnosis or medical advice — only orientation to help you choose a clinic specialty. "
        "In the UAE, **999** is the police/ambulance emergency number for life-threatening situations."
    )

    reply = (
        f"Based on what you shared, a reasonable next step is to book with a **{specialist}** specialist for an evaluation.{doc_line}{prep_line}\n\n"
        + " ".join(parts)
        + disclaimer
    ).strip()

    return {"reply": reply, "specialist": specialist}


@ai_blueprint.route("/api/ai/chat", methods=["POST"])
def ai_chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    raw_sid = data.get("session_id")
    session_id = str(raw_sid).strip()[:128] if raw_sid else "default"

    user_id = _optional_user_id()

    if not message:
        return jsonify({"reply": "Please describe your symptoms or ask how to use SehaLink.", "specialist": None, "session_id": session_id}), 200

    if len(message) > 2000:
        return jsonify({"reply": "Please shorten your message to a few sentences.", "specialist": None, "session_id": session_id}), 200

    _save_chat_row(user_id, session_id, "user", message)

    session = get_session(session_id)

    greetings = ["hi", "hello", "hey", "good morning", "good afternoon", "good evening", "salam", "marhaba", "howdy", "sup"]
    msg_clean = message.lower().strip().rstrip("!").rstrip(".")
    if msg_clean in greetings or (len(message.split()) <= 4 and any(g in message.lower() for g in greetings)):
        reset_session(session_id)
        reply = (
            "Hi — I'm SehaLink's **triage-style assistant**. I can suggest **which type of specialist** often sees concerns like yours, "
            "and when to seek **urgent** care. I **cannot** diagnose or prescribe.\n\n"
            "What symptoms or concerns can I help route today?"
        )
        _save_chat_row(user_id, session_id, "assistant", reply)
        return jsonify({"reply": reply, "specialist": None, "session_id": session_id}), 200

    thanks_words = ["thank you", "thanks", "thx", "great thanks", "perfect", "awesome", "ok thanks", "okay thanks", "cheers"]
    if any(t in message.lower() for t in thanks_words):
        sessions.pop(session_id, None)
        reply = "You're welcome — take care, and use **My Appointments** to manage bookings."
        _save_chat_row(user_id, session_id, "assistant", reply)
        return jsonify({"reply": reply, "specialist": None, "session_id": session_id}), 200

    history_blob = _recent_user_blob(session_id, 10)
    triage_text = (history_blob + " " + message).strip()[-4000:]
    red = detect_red_flags(triage_text)

    if session["stage"] == "initial":
        website_help = detect_website_help(message)
        if website_help:
            _save_chat_row(user_id, session_id, "assistant", website_help)
            return jsonify({"reply": website_help, "specialist": None, "session_id": session_id}), 200

        specialist = detect_specialist(triage_text)
        if not specialist:
            reply = (
                "I could not map that to a specialty yet. Where is the problem (chest, head, skin, stomach, etc.), "
                "and is it **sudden** or ongoing? If you already mentioned symptoms earlier in this chat, I've re-read them — "
                "try adding **one main symptom word** (for example *rash*, *cough*, *fever*). I only suggest specialties — not diagnoses."
            )
            if red:
                reply = red + "\n\n" + reply
            _save_chat_row(user_id, session_id, "assistant", reply)
            return jsonify({"reply": reply, "specialist": None, "session_id": session_id}), 200

        session["stage"] = "followup"
        session["initial_message"] = message
        session["specialist"] = specialist
        session["followup_index"] = 0
        session["answers"] = {}
        session["red_flag_note"] = red

        intro = (
            f"From your description, many similar concerns are often discussed first with a **{specialist}** clinician — "
            f"but **only an in-person visit** can evaluate you properly."
        )
        if red:
            intro = red + "\n\n" + intro
        _, first_q = FOLLOWUP_QUESTIONS[0]
        reply = f"{intro}\n\nTo narrow safe guidance, {first_q}"
        _save_chat_row(user_id, session_id, "assistant", reply)
        return jsonify({"reply": reply, "specialist": None, "session_id": session_id}), 200

    if session["stage"] == "followup":
        idx = session["followup_index"]
        key, _ = FOLLOWUP_QUESTIONS[idx]
        session["answers"][key] = message
        session["followup_index"] += 1

        if session["followup_index"] < len(FOLLOWUP_QUESTIONS):
            _, next_q = FOLLOWUP_QUESTIONS[session["followup_index"]]
            _save_chat_row(user_id, session_id, "assistant", next_q)
            return jsonify({"reply": next_q, "specialist": None, "session_id": session_id}), 200

        result = build_final_recommendation(session)
        sessions.pop(session_id, None)
        _save_chat_row(user_id, session_id, "assistant", result["reply"])
        return jsonify({**result, "session_id": session_id}), 200

    sessions.pop(session_id, None)
    reply = "Describe symptoms for a specialty suggestion, or ask how booking works on SehaLink."
    _save_chat_row(user_id, session_id, "assistant", reply)
    return jsonify({"reply": reply, "specialist": None, "session_id": session_id}), 200


if __name__ == "__main__":
    from flask import Flask
    from flask_cors import CORS

    standalone_app = Flask(__name__)
    CORS(standalone_app)
    standalone_app.register_blueprint(ai_blueprint)
    print("[SehaLink AI] Running at http://localhost:5001")
    standalone_app.run(debug=False, host="0.0.0.0", port=5001)
