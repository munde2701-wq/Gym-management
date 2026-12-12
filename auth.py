"""Authentication: users table, salted PBKDF2 password hashing, roles (admin / trainer)."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import hmac
import os
import secrets
import smtplib
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import sqlite3
import database as db

ROLES = ["admin", "trainer"]
ITERATIONS = 200_000
RESET_TOKEN_TTL = timedelta(hours=1)

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'trainer',
    full_name TEXT,
    email TEXT
);
CREATE TABLE IF NOT EXISTS password_resets (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    used_at TEXT
);
"""

# Pages each role may open
ROLE_PAGES = {
    "admin": ["Home", "Dashboard", "Members", "Fees & Payments", "Attendance", "Workout Tracking",
              "AI Insights", "AI Assistant", "Classes", "About", "Users"],
    "trainer": ["Home", "Members", "Attendance", "Workout Tracking", "AI Insights", "Classes", "About"],
}


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{salt.hex()}${h.hex()}"


def verify_password(password, stored):
    try:
        salt_hex, hash_hex = stored.split("$")
        h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), ITERATIONS)
        return hmac.compare_digest(h.hex(), hash_hex)
    except ValueError:
        return False


def init_auth(path=None):
    """Create the users table and a default admin (change the password after first login!)."""
    with db.get_conn(path) as c:
        c.executescript(USERS_SCHEMA)
        columns = {row["name"] for row in c.execute("PRAGMA table_info(users)")}
        if "email" not in columns:
            c.execute("ALTER TABLE users ADD COLUMN email TEXT")
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            c.execute("INSERT INTO users(username,password_hash,role,full_name) VALUES (?,?,?,?)",
                      ("admin", hash_password("admin123"), "admin", "Gym Admin"))


def create_user(username, password, role="trainer", full_name="", path=None, email=""):
    username = username.strip().lower()
    if len(username) < 3:
        raise ValueError("Username must be at least 3 characters")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters")
    if role not in ROLES:
        raise ValueError("Invalid role")
    email = _validated_email(email)
    with db.get_conn(path) as c:
        try:
            c.execute(
                "INSERT INTO users(username,password_hash,role,full_name,email) VALUES (?,?,?,?,?)",
                (username, hash_password(password), role, full_name, email))
        except sqlite3.IntegrityError:
            raise ValueError("Username already exists")


def authenticate(username, password, path=None):
    """Return the user dict on success, else None."""
    with db.get_conn(path) as c:
        r = c.execute("SELECT * FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
    if r and verify_password(password, r["password_hash"]):
        return {"id": r["id"], "username": r["username"], "role": r["role"], "full_name": r["full_name"]}
    return None


def change_password(user_id, old, new, path=None):
    if len(new) < 6:
        raise ValueError("New password must be at least 6 characters")
    with db.get_conn(path) as c:
        r = c.execute("SELECT password_hash FROM users WHERE id=?", (user_id,)).fetchone()
        if not r or not verify_password(old, r["password_hash"]):
            raise ValueError("Current password is incorrect")
        c.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new), user_id))


def list_users(path=None):
    with db.get_conn(path) as c:
        return [dict(r) for r in c.execute(
            "SELECT id,username,role,full_name,email FROM users ORDER BY username")]


def _validated_email(email):
    email = (email or "").strip()
    if email and ("@" not in email or any(char.isspace() for char in email)):
        raise ValueError("Enter a valid email address")
    return email


def set_user_email(user_id, email, path=None):
    email = _validated_email(email)
    with db.get_conn(path) as c:
        cur = c.execute("UPDATE users SET email=? WHERE id=?", (email or None, user_id))
        if cur.rowcount == 0:
            raise ValueError("User not found")


def create_password_reset_token(username, path=None):
    username = (username or "").strip().lower()
    if not username:
        return None
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    with db.get_conn(path) as c:
        user = c.execute("SELECT id,email FROM users WHERE username=?", (username,)).fetchone()
        if not user or not user["email"]:
            return None
        c.execute("DELETE FROM password_resets WHERE user_id=?", (user["id"],))
        c.execute(
            "INSERT INTO password_resets(token_hash,user_id,expires_at) VALUES (?,?,?)",
            (token_hash, user["id"], (now + RESET_TOKEN_TTL).isoformat(timespec="seconds")))
        return user["email"], token


def consume_password_reset_token(token, new_password, path=None):
    if len(new_password) < 6:
        raise ValueError("Password must be at least 6 characters")
    if not token:
        raise ValueError("This password reset link is invalid or expired")
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db.get_conn(path) as c:
        c.execute("BEGIN IMMEDIATE")
        cur = c.execute(
            """UPDATE password_resets SET used_at=?
               WHERE token_hash=? AND used_at IS NULL AND expires_at>?""",
            (now, token_hash, now))
        if cur.rowcount != 1:
            raise ValueError("This password reset link is invalid or expired")
        user_id = c.execute(
            "SELECT user_id FROM password_resets WHERE token_hash=?", (token_hash,)).fetchone()["user_id"]
        c.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new_password), user_id))


def request_password_reset(username):
    host = os.environ.get("GYM_SMTP_HOST", "").strip()
    sender = os.environ.get("GYM_SMTP_FROM", "").strip()
    app_url = os.environ.get("GYM_APP_URL", "").strip()
    if not host or not sender or not app_url:
        raise RuntimeError(
            "Password recovery email is not configured. Set GYM_SMTP_HOST, "
            "GYM_SMTP_FROM, and GYM_APP_URL.")
    parts = urlsplit(app_url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise RuntimeError("GYM_APP_URL must be an absolute http:// or https:// URL.")
    try:
        port = int(os.environ.get("GYM_SMTP_PORT", "587"))
    except ValueError:
        raise RuntimeError("GYM_SMTP_PORT must be a valid port number")
    smtp_user = os.environ.get("GYM_SMTP_USER", "").strip()
    smtp_password = os.environ.get("GYM_SMTP_PASSWORD", "")
    if bool(smtp_user) != bool(smtp_password):
        raise RuntimeError("Set both GYM_SMTP_USER and GYM_SMTP_PASSWORD, or neither.")

    reset = create_password_reset_token(username)
    if not reset:
        return False
    recipient, token = reset
    query = parse_qsl(parts.query, keep_blank_values=True)
    query.append(("reset_token", token))
    reset_url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))

    message = EmailMessage()
    message["Subject"] = "Reset your FitZone password"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        "A password reset was requested for your FitZone account.\n\n"
        f"Use this one-time link within one hour:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email.")
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.ehlo()
            if os.environ.get("GYM_SMTP_USE_TLS", "true").lower() in ("1", "true", "yes"):
                smtp.starttls()
                smtp.ehlo()
            if smtp_user:
                smtp.login(smtp_user, smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError) as ex:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with db.get_conn() as c:
            c.execute("DELETE FROM password_resets WHERE token_hash=?", (token_hash,))
        raise RuntimeError("Unable to send the reset email. Check the SMTP settings and try again.") from ex
    return True


def delete_user(user_id, path=None):
    with db.get_conn(path) as c:
        admins = c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
        u = c.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
        if u and u["role"] == "admin" and admins <= 1:
            raise ValueError("Cannot delete the last admin")
        c.execute("DELETE FROM users WHERE id=?", (user_id,))
