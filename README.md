# SehaLink — Healthcare Appointment Platform

SehaLink is a full-stack web platform that allows patients to browse doctors by specialty, view available time slots, and book appointments online. It includes an AI-powered health assistant that recommends which specialist to visit based on symptoms.

---

## Project Structure

```
sehalink/
├── index.html          ← Main landing page (hero, specialties, doctors, how it works)
├── admin.html          ← Admin dashboard (manage doctors, appointments, users)
├── style.css           ← Global stylesheet (digital blue theme, fully responsive)
├── app.js              ← Frontend JavaScript (auth, booking, AI chat, filters)
├── admin.js            ← Admin panel JavaScript (CRUD operations, stats)
├── db_backend.py       ← Main Flask backend (auth, doctors, appointments, time slots)
├── ai_backend.py       ← AI symptom assistant (symptom → specialist mapping)
├── security.py         ← Security middleware (rate limiting, JWT, CORS, sanitization)
├── database.db         ← SQLite database (auto-created on first run)
├── requirements.txt    ← Python dependencies
└── README.md           ← This file
```

---

## Quick Start

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 2. Start the Backend Server

The main backend (`db_backend.py`) includes the AI assistant as a registered blueprint, so you only need to run **one server**:

```bash
python3 db_backend.py
```

The server will start at: **http://localhost:5000**

On first run, it will automatically:
- Create the `database.db` SQLite file
- Seed 12 medical specialties
- Seed 15 sample doctors
- Generate time slots for the next 7 days
- Create a default admin account

### 3. Open the Website

Open `index.html` in your browser, or navigate to:

```
http://localhost:5000
```

The Flask server also serves all static files (HTML, CSS, JS).

---

## Default Admin Credentials

| Field    | Value                  |
|----------|------------------------|
| Email    | admin@sehalink.com     |
| Password | Admin@SehaLink1        |

Access the admin panel at: **http://localhost:5000/admin.html**

---

## API Endpoints

### Authentication

| Method | Endpoint          | Description              |
|--------|-------------------|--------------------------|
| POST   | /api/register     | Register a new user      |
| POST   | /api/login        | Log in and receive JWT   |

### Doctors & Specialties

| Method | Endpoint                        | Description                         |
|--------|---------------------------------|-------------------------------------|
| GET    | /api/specialties                | List all specialties                |
| GET    | /api/doctors                    | List doctors (filter by specialty)  |
| GET    | /api/doctors/{id}               | Get a single doctor profile         |
| GET    | /api/doctors/{id}/slots         | Get available time slots            |

### Appointments (requires JWT)

| Method | Endpoint                          | Description                  |
|--------|-----------------------------------|------------------------------|
| POST   | /api/appointments                 | Book an appointment          |
| GET    | /api/appointments                 | Get my appointments          |
| PUT    | /api/appointments/{id}/cancel     | Cancel an appointment        |

### AI Assistant

| Method | Endpoint       | Description                              |
|--------|----------------|------------------------------------------|
| POST   | /api/ai/chat   | Send a symptom message, get specialist   |

### Admin (requires Admin JWT)

| Method | Endpoint                                  | Description                    |
|--------|-------------------------------------------|--------------------------------|
| GET    | /api/admin/users                          | List all users                 |
| GET    | /api/admin/appointments                   | List all appointments          |
| POST   | /api/admin/doctors                        | Add a new doctor               |
| DELETE | /api/admin/doctors/{id}                   | Remove a doctor                |
| PUT    | /api/admin/appointments/{id}/status       | Update appointment status      |

---

## Security Features

| Feature           | Implementation                                    |
|-------------------|---------------------------------------------------|
| Password Hashing  | bcrypt (salted, never stored in plain text)       |
| Authentication    | JWT tokens (expire after 8 hours)                 |
| Rate Limiting     | Flask-Limiter (10 login attempts/min per IP)      |
| CORS Protection   | Only allows requests from SehaLink domains        |
| Input Sanitization| HTML escaping + regex validation on all inputs    |
| Security Headers  | X-Frame-Options, X-XSS-Protection, CSP headers   |
| IP Blocking       | Configurable IP blacklist in security.py          |

---

## AI Health Assistant

The AI assistant uses a **keyword-based symptom mapping** system that covers 12 medical specialties:

- Cardiology, Neurology, Dermatology, Orthopedics
- Pediatrics, Ophthalmology, Gynecology, Psychiatry
- ENT, Endocrinology, Dentistry, General Practice

**Example queries:**
- "I have chest pain and shortness of breath" → Cardiology
- "My child has a high fever" → Pediatrics
- "I've been feeling very anxious and can't sleep" → Psychiatry
- "I have a rash on my arm" → Dermatology

---

## Password Policy

Passwords must:
- Be at least 8 characters long
- Contain at least one uppercase letter
- Contain at least one digit

---

## Customization

### Change the Admin Password
Log in as admin and update via the database, or modify the seed in `db_backend.py`:
```python
pw_hash = bcrypt.hashpw("YourNewPassword".encode(), bcrypt.gensalt()).decode()
```

### Add More Doctors
Use the Admin Panel → Add Doctor, or use the API endpoint directly.

### Change the Port
In `db_backend.py`, change the last line:
```python
app.run(debug=False, host="0.0.0.0", port=5000)
```

### Production Deployment
1. Change `JWT_SECRET_KEY` and `SECRET_KEY` in `db_backend.py` and `security.py`
2. Set `debug=False` (already set)
3. Use a production WSGI server: `gunicorn db_backend:app`
4. Add a real SSL certificate for HTTPS

---

## Tech Stack

| Layer    | Technology                        |
|----------|-----------------------------------|
| Frontend | HTML5, CSS3, Vanilla JavaScript   |
| Backend  | Python 3, Flask                   |
| Database | SQLite (via Python sqlite3)       |
| Auth     | JWT (Flask-JWT-Extended)          |
| Security | Flask-Limiter, Flask-CORS, bcrypt |
| Icons    | Font Awesome 6                    |
| Fonts    | Google Fonts (Inter)              |

---

*SehaLink — Your health, simplified.*
