"""Authentication: users table, salted PBKDF2 password hashing, roles (admin / trainer)."""
import hashlib
import hmac
import os
import database as db

ROLES = ["admin", "trainer"]
ITERATIONS = 200_000

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'trainer',
    full_name TEXT
);
"""

# Pages each role may open
ROLE_PAGES = {
    "admin": ["Home", "Dashboard", "Members", "Fees & Payments", "Attendance", "Workout Tracking",
              "AI Insights", "AI Assistant", "Users"],
    "trainer": ["Home", "Members", "Attendance", "Workout Tracking", "AI Insights"],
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
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            c.execute("INSERT INTO users(username,password_hash,role,full_name) VALUES (?,?,?,?)",
                      ("admin", hash_password("admin123"), "admin", "Gym Admin"))


def create_user(username, password, role="trainer", full_name="", path=None):
    username = username.strip().lower()
    if len(username) < 3:
        raise ValueError("Username must be at least 3 characters")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters")
    if role not in ROLES:
        raise ValueError("Invalid role")
    with db.get_conn(path) as c:
        try:
            c.execute("INSERT INTO users(username,password_hash,role,full_name) VALUES (?,?,?,?)",
                      (username, hash_password(password), role, full_name))
        except Exception:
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
        return [dict(r) for r in c.execute("SELECT id,username,role,full_name FROM users ORDER BY username")]


def delete_user(user_id, path=None):
    with db.get_conn(path) as c:
        admins = c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
        u = c.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
        if u and u["role"] == "admin" and admins <= 1:
            raise ValueError("Cannot delete the last admin")
        c.execute("DELETE FROM users WHERE id=?", (user_id,))
