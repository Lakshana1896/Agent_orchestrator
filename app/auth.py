import hashlib
import json
import os
import re
import secrets
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

USERS_FILE = Path("outputs/users.json")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", _normalize_email(email)))


def _is_gmail(email: str) -> bool:
    norm = _normalize_email(email)
    return norm.endswith("@gmail.com") or norm.endswith("@googlemail.com")


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return f"{salt}${digest}"


def _verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    actual = _hash_password(password, salt).split("$", 1)[1]
    return secrets.compare_digest(actual, expected)


def _get_pg_conn():
    db_url = os.environ.get("DATABASE_URL", "").strip()
    if not db_url:
        return None
    try:
        import psycopg

        conn = psycopg.connect(db_url, autocommit=True)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_users (
                email TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
            """
        )
        return conn
    except Exception:
        return None


def _load_local_users() -> dict[str, str]:
    if not USERS_FILE.exists():
        return {}
    try:
        return json.loads(USERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_local_users(users: dict[str, str]) -> None:
    USERS_FILE.parent.mkdir(exist_ok=True)
    USERS_FILE.write_text(json.dumps(users, indent=2), encoding="utf-8")


def send_auth_notification(to_email: str, event: str) -> tuple[bool, str]:
    norm_email = _normalize_email(to_email)
    if not _is_gmail(norm_email):
        return False, "Please use a @gmail.com address so login alerts can be delivered."

    host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    sender = os.environ.get("SMTP_FROM", user).strip()

    if not (host and user and password and sender):
        return False, "Gmail SMTP is not configured in .env. Sign-in requires email delivery."

    msg = EmailMessage()
    msg["Subject"] = f"Agent Orchestrator — {event}"
    msg["From"] = sender
    msg["To"] = norm_email
    msg.set_content(
        f"Hello,\n\n"
        f"A {event.lower()} just occurred for your Agent Orchestrator account ({norm_email}).\n"
        f"If this wasn't you, change your password right away.\n"
    )

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, f"Verification alert sent to {norm_email}."
    except Exception as exc:
        return False, f"Could not send Gmail notification: {exc}"


def register_user(email: str, password: str) -> tuple[bool, str]:
    norm_email = _normalize_email(email)
    if not _is_valid_email(norm_email) or not _is_gmail(norm_email):
        return False, "Enter a valid @gmail.com address."
    if len(password) < 8:
        return False, "Password must be at least 8 characters."

    pw_hash = _hash_password(password)
    conn = _get_pg_conn()
    if conn is not None:
        try:
            with conn:
                existing = conn.execute(
                    "SELECT 1 FROM app_users WHERE email = %s",
                    (norm_email,),
                ).fetchone()
                if existing:
                    return False, "An account with this email already exists."
                conn.execute(
                    "INSERT INTO app_users (email, password_hash) VALUES (%s, %s)",
                    (norm_email, pw_hash),
                )
            return True, "Account created. You can sign in now."
        finally:
            conn.close()

    users = _load_local_users()
    if norm_email in users:
        return False, "An account with this email already exists."
    users[norm_email] = pw_hash
    _save_local_users(users)
    return True, "Account created. You can sign in now."


def authenticate_user(email: str, password: str) -> tuple[bool, str]:
    norm_email = _normalize_email(email)
    if not _is_valid_email(norm_email) or not password:
        return False, "Enter a valid email and password."

    conn = _get_pg_conn()
    if conn is not None:
        try:
            row = conn.execute(
                "SELECT password_hash FROM app_users WHERE email = %s",
                (norm_email,),
            ).fetchone()
            if not row or not _verify_password(password, row[0]):
                return False, "Invalid email or password."
            return True, norm_email
        finally:
            conn.close()

    users = _load_local_users()
    stored = users.get(norm_email)
    if not stored or not _verify_password(password, stored):
        return False, "Invalid email or password."
    return True, norm_email