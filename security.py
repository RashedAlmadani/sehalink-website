"""
security.py — SehaLink Firewall & Security Middleware
------------------------------------------------------
Handles:
  - Rate limiting (brute-force protection)
  - CORS (cross-origin request control)
  - JWT token configuration (secret from environment in production)
  - Token blocklist for logout
  - Input sanitization (XSS / injection prevention)
"""

import os
import re
import html
from flask import request, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from datetime import timedelta

BLOCKED_IPS = set()

# Prefer explicit JWT secret, then app SECRET_KEY; never ship a known default in production.
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or os.environ.get("SECRET_KEY")
if not JWT_SECRET_KEY:
    JWT_SECRET_KEY = "sehalink-dev-only-change-me"

JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)

ALLOWED_ORIGINS = os.environ.get("CORS_ORIGINS", "*")

# In-memory revoked token identifiers (JIT). Fine for single-process dev/small deploys.
REVOKED_JTIS = set()


def revoke_jti(jti: str) -> None:
    if jti:
        REVOKED_JTIS.add(jti)


def init_security(app):
    """Attach all security extensions to the Flask app."""

    cors_origins = ALLOWED_ORIGINS.strip()
    if cors_origins != "*":
        origin_list = [o.strip() for o in cors_origins.split(",") if o.strip()]
        CORS(
            app,
            resources={r"/api/*": {"origins": origin_list, "supports_credentials": True}},
        )
    else:
        CORS(app, resources={r"/api/*": {"origins": "*"}})

    app.config["JWT_SECRET_KEY"] = JWT_SECRET_KEY
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = JWT_ACCESS_TOKEN_EXPIRES
    app.config["JWT_BLOCKLIST_ENABLED"] = True

    jwt = JWTManager(app)

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload):
        return jwt_payload.get("jti") in REVOKED_JTIS

    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["200 per day", "50 per hour"],
        storage_uri="memory://",
    )

    @app.before_request
    def block_ips():
        if request.remote_addr in BLOCKED_IPS:
            return jsonify({"error": "Access denied."}), 403

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
            "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
            "img-src 'self' data: https:;"
        )
        return response

    return limiter, jwt


def sanitize_string(value: str, max_length: int = 255) -> str:
    if not isinstance(value, str):
        return ""
    value = html.escape(value.strip())
    return value[:max_length]


def sanitize_person_name(value: str, max_length: int = 100) -> str:
    """Safe display name for DB: trim and strip angle brackets; do not HTML-escape (avoids broken names)."""
    if not isinstance(value, str):
        return ""
    name = " ".join(value.strip().split())
    name = re.sub(r"[<>\"]+", "", name)
    return name[:max_length]


def sanitize_email(email: str) -> str:
    """
    Normalize login/register email. Must NOT use html.escape — that can change the address
    and break lookups (e.g. quotes, entities).
    """
    if not isinstance(email, str):
        return ""
    email = email.strip().lower()
    if len(email) > 254:
        email = email[:254]
    # Local part: letters, digits, common symbols (+ for Gmail aliases). Hyphen only inside class safely:
    pattern = r"^[-a-z0-9_.+]+@[-a-z0-9.]+\.[a-z]{2,}$"
    if not re.match(pattern, email):
        return ""
    return email


def sanitize_emirates_id(value: str) -> str:
    """
    UAE Emirates ID: 15 digits (often shown as 784-YYYY-…). Store digits only for consistency.
    Returns empty string if invalid.
    """
    if not isinstance(value, str):
        return ""
    digits = re.sub(r"\D", "", value.strip())
    if len(digits) != 15:
        return ""
    if not digits.startswith("784"):
        return ""
    return digits


def sanitize_phone(value: str, max_length: int = 24) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"[^\d+()\-\s]", "", value.strip())[:max_length]


def sanitize_int(value, min_val=0, max_val=999999) -> int:
    try:
        v = int(value)
        return max(min_val, min(max_val, v))
    except (TypeError, ValueError):
        return min_val


def validate_password(password: str) -> tuple[bool, str]:
    if not isinstance(password, str):
        return False, "Password is required."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."
    return True, "OK"


def validate_iso_date(d: str) -> str | None:
    """Return normalized YYYY-MM-DD if valid calendar date, else None."""
    if not d or not isinstance(d, str):
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", d.strip())
    if not m:
        return None
    y, mo, da = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if mo < 1 or mo > 12 or da < 1 or da > 31:
        return None
    from datetime import date as date_cls

    try:
        date_cls(y, mo, da)
    except ValueError:
        return None
    return f"{y:04d}-{mo:02d}-{da:02d}"
