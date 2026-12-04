"""SQLite data layer for the AI Gym Management System."""
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
import os

DB_PATH = os.environ.get("GYM_DB", "gym.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    duration_days INTEGER NOT NULL,
    price REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    age INTEGER,
    gender TEXT,
    height_cm REAL,
    weight_kg REAL,
    goal TEXT DEFAULT 'General Fitness',
    level TEXT DEFAULT 'Beginner',
    plan_id INTEGER REFERENCES plans(id),
    join_date TEXT NOT NULL,
    expiry_date TEXT,
    active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id),
    amount REAL NOT NULL,
    method TEXT DEFAULT 'Cash',
    paid_on TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT
);
CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id),
    check_in TEXT NOT NULL,
    check_out TEXT
);
CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id),
    logged_on TEXT NOT NULL,
    exercise TEXT NOT NULL,
    sets INTEGER,
    reps INTEGER,
    weight_kg REAL,
    notes TEXT
);
"""

DEFAULT_PLANS = [("Monthly", 30, 1500), ("Quarterly", 90, 4000),
                 ("Half-Yearly", 180, 7000), ("Yearly", 365, 12000)]


@contextmanager
def get_conn(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(path=None):
    with get_conn(path) as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0:
            c.executemany("INSERT INTO plans(name,duration_days,price) VALUES (?,?,?)", DEFAULT_PLANS)


# ---------- plans ----------
def list_plans(path=None):
    with get_conn(path) as c:
        return [dict(r) for r in c.execute("SELECT * FROM plans ORDER BY duration_days")]


# ---------- members ----------
def add_member(name, plan_id, phone="", email="", age=None, gender="", height_cm=None,
               weight_kg=None, goal="General Fitness", level="Beginner",
               join_date=None, path=None):
    if not name.strip():
        raise ValueError("Name is required")
    join = join_date or date.today().isoformat()
    with get_conn(path) as c:
        plan = c.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
        if not plan:
            raise ValueError("Invalid plan")
        expiry = (date.fromisoformat(join) + timedelta(days=plan["duration_days"])).isoformat()
        cur = c.execute(
            """INSERT INTO members(name,phone,email,age,gender,height_cm,weight_kg,goal,level,
               plan_id,join_date,expiry_date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (name.strip(), phone, email, age, gender, height_cm, weight_kg, goal, level,
             plan_id, join, expiry))
        mid = cur.lastrowid
        c.execute("""INSERT INTO payments(member_id,amount,method,paid_on,period_start,period_end)
                     VALUES (?,?,?,?,?,?)""", (mid, plan["price"], "Cash", join, join, expiry))
        return mid


def update_member(member_id, path=None, **fields):
    allowed = {"name", "phone", "email", "age", "gender", "height_cm", "weight_kg",
               "goal", "level", "active"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    if not fields:
        return
    sets = ", ".join(f"{k}=?" for k in fields)
    with get_conn(path) as c:
        c.execute(f"UPDATE members SET {sets} WHERE id=?", (*fields.values(), member_id))


def delete_member(member_id, path=None):
    with get_conn(path) as c:
        for t in ("workouts", "attendance", "payments"):
            c.execute(f"DELETE FROM {t} WHERE member_id=?", (member_id,))
        c.execute("DELETE FROM members WHERE id=?", (member_id,))


def get_member(member_id, path=None):
    with get_conn(path) as c:
        r = c.execute("""SELECT m.*, p.name AS plan_name FROM members m
                         LEFT JOIN plans p ON p.id=m.plan_id WHERE m.id=?""", (member_id,)).fetchone()
        return dict(r) if r else None


def list_members(search="", only_active=False, path=None):
    q = """SELECT m.*, p.name AS plan_name FROM members m
           LEFT JOIN plans p ON p.id=m.plan_id WHERE (m.name LIKE ? OR m.phone LIKE ?)"""
    args = [f"%{search}%", f"%{search}%"]
    if only_active:
        q += " AND m.active=1"
    q += " ORDER BY m.name"
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(q, args)]


# ---------- fees ----------
def renew_membership(member_id, plan_id, method="Cash", paid_on=None, path=None):
    """Renew: extends from current expiry if still valid, otherwise from today."""
    paid = paid_on or date.today().isoformat()
    with get_conn(path) as c:
        m = c.execute("SELECT * FROM members WHERE id=?", (member_id,)).fetchone()
        plan = c.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
        if not m or not plan:
            raise ValueError("Invalid member or plan")
        start = date.fromisoformat(paid)
        if m["expiry_date"] and date.fromisoformat(m["expiry_date"]) > start:
            start = date.fromisoformat(m["expiry_date"])
        end = start + timedelta(days=plan["duration_days"])
        c.execute("""INSERT INTO payments(member_id,amount,method,paid_on,period_start,period_end)
                     VALUES (?,?,?,?,?,?)""",
                  (member_id, plan["price"], method, paid, start.isoformat(), end.isoformat()))
        c.execute("UPDATE members SET plan_id=?, expiry_date=?, active=1 WHERE id=?",
                  (plan_id, end.isoformat(), member_id))
        return end.isoformat()


def list_payments(member_id=None, path=None):
    q = """SELECT pay.*, m.name FROM payments pay JOIN members m ON m.id=pay.member_id"""
    args = []
    if member_id:
        q += " WHERE pay.member_id=?"
        args.append(member_id)
    q += " ORDER BY pay.paid_on DESC, pay.id DESC"
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(q, args)]


def expiring_members(days=7, path=None):
    today = date.today()
    limit = (today + timedelta(days=days)).isoformat()
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(
            """SELECT * FROM members WHERE active=1 AND expiry_date BETWEEN ? AND ?
               ORDER BY expiry_date""", (today.isoformat(), limit))]


def expired_members(path=None):
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM members WHERE expiry_date < ? ORDER BY expiry_date",
            (date.today().isoformat(),))]


def monthly_revenue(path=None):
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(
            """SELECT substr(paid_on,1,7) AS month, SUM(amount) AS revenue
               FROM payments GROUP BY month ORDER BY month""")]


# ---------- attendance ----------
def check_in(member_id, when=None, path=None):
    when = when or datetime.now().isoformat(timespec="minutes")
    with get_conn(path) as c:
        m = c.execute("SELECT * FROM members WHERE id=?", (member_id,)).fetchone()
        if not m:
            raise ValueError("Member not found")
        if m["expiry_date"] and m["expiry_date"] < when[:10]:
            raise ValueError("Membership expired - please renew")
        open_ = c.execute("SELECT id FROM attendance WHERE member_id=? AND check_out IS NULL",
                          (member_id,)).fetchone()
        if open_:
            raise ValueError("Already checked in")
        c.execute("INSERT INTO attendance(member_id,check_in) VALUES (?,?)", (member_id, when))


def check_out(member_id, when=None, path=None):
    when = when or datetime.now().isoformat(timespec="minutes")
    with get_conn(path) as c:
        row = c.execute("SELECT id FROM attendance WHERE member_id=? AND check_out IS NULL",
                        (member_id,)).fetchone()
        if not row:
            raise ValueError("No open check-in")
        c.execute("UPDATE attendance SET check_out=? WHERE id=?", (when, row["id"]))


def attendance_for(member_id=None, day=None, path=None):
    q = "SELECT a.*, m.name FROM attendance a JOIN members m ON m.id=a.member_id WHERE 1=1"
    args = []
    if member_id:
        q += " AND a.member_id=?"; args.append(member_id)
    if day:
        q += " AND substr(a.check_in,1,10)=?"; args.append(day)
    q += " ORDER BY a.check_in DESC"
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(q, args)]


def last_visit(member_id, path=None):
    with get_conn(path) as c:
        r = c.execute("SELECT MAX(check_in) AS d FROM attendance WHERE member_id=?",
                      (member_id,)).fetchone()
        return r["d"][:10] if r and r["d"] else None


def visits_in_last(member_id, days=30, path=None):
    since = (date.today() - timedelta(days=days)).isoformat()
    with get_conn(path) as c:
        return c.execute("""SELECT COUNT(DISTINCT substr(check_in,1,10)) FROM attendance
                            WHERE member_id=? AND substr(check_in,1,10)>=?""",
                         (member_id, since)).fetchone()[0]


# ---------- workouts ----------
def log_workout(member_id, exercise, sets, reps, weight_kg=0, notes="", logged_on=None, path=None):
    with get_conn(path) as c:
        c.execute("""INSERT INTO workouts(member_id,logged_on,exercise,sets,reps,weight_kg,notes)
                     VALUES (?,?,?,?,?,?,?)""",
                  (member_id, logged_on or date.today().isoformat(), exercise, sets, reps,
                   weight_kg, notes))


def list_workouts(member_id, path=None):
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM workouts WHERE member_id=? ORDER BY logged_on DESC, id DESC", (member_id,))]


def exercise_progress(member_id, exercise, path=None):
    """Best (max) weight per day for one exercise - used for progress charts."""
    with get_conn(path) as c:
        return [dict(r) for r in c.execute(
            """SELECT logged_on, MAX(weight_kg) AS max_weight, SUM(sets*reps) AS total_reps
               FROM workouts WHERE member_id=? AND exercise=? GROUP BY logged_on
               ORDER BY logged_on""", (member_id, exercise))]


def dashboard_stats(path=None):
    today = date.today().isoformat()
    month = today[:7]
    with get_conn(path) as c:
        return {
            "total_members": c.execute("SELECT COUNT(*) FROM members").fetchone()[0],
            "active_members": c.execute(
                "SELECT COUNT(*) FROM members WHERE active=1 AND expiry_date>=?", (today,)).fetchone()[0],
            "expired_members": c.execute(
                "SELECT COUNT(*) FROM members WHERE expiry_date<?", (today,)).fetchone()[0],
            "today_visits": c.execute(
                "SELECT COUNT(*) FROM attendance WHERE substr(check_in,1,10)=?", (today,)).fetchone()[0],
            "month_revenue": c.execute(
                "SELECT COALESCE(SUM(amount),0) FROM payments WHERE substr(paid_on,1,7)=?",
                (month,)).fetchone()[0],
        }
