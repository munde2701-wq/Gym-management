import os, sys, tempfile
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import database as db
import ai_assistant as ai


@pytest.fixture
def path():
    f = tempfile.NamedTemporaryFile(suffix=".db", delete=False); f.close()
    db.DB_PATH = f.name
    db.init_db()
    yield f.name
    os.unlink(f.name)


def test_add_member_creates_payment_and_expiry(path):
    plan = db.list_plans()[0]
    mid = db.add_member("Test User", plan["id"])
    m = db.get_member(mid)
    assert m["expiry_date"] == (date.today() + timedelta(days=plan["duration_days"])).isoformat()
    assert len(db.list_payments(mid)) == 1


def test_renew_extends_from_expiry(path):
    plan = db.list_plans()[0]
    mid = db.add_member("A", plan["id"])
    old = db.get_member(mid)["expiry_date"]
    new = db.renew_membership(mid, plan["id"])
    assert new == (date.fromisoformat(old) + timedelta(days=30)).isoformat()


def test_attendance_rules(path):
    mid = db.add_member("A", db.list_plans()[0]["id"])
    db.check_in(mid)
    with pytest.raises(ValueError):
        db.check_in(mid)
    db.check_out(mid)
    with pytest.raises(ValueError):
        db.check_out(mid)


def test_expired_member_cannot_check_in(path):
    mid = db.add_member("Old", db.list_plans()[0]["id"],
                        join_date=(date.today() - timedelta(days=100)).isoformat())
    with pytest.raises(ValueError):
        db.check_in(mid)


def test_workout_progress(path):
    mid = db.add_member("A", db.list_plans()[0]["id"])
    db.log_workout(mid, "Squat", 3, 5, 60)
    db.log_workout(mid, "Squat", 3, 5, 70)
    assert db.exercise_progress(mid, "Squat")[0]["max_weight"] == 70


def test_bmi_and_plan(path):
    assert ai.bmi(70, 175)[1] == "Normal"
    mid = db.add_member("A", db.list_plans()[0]["id"], goal="Muscle Gain", level="Beginner")
    assert "Day 1" in ai.generate_workout_plan(db.get_member(mid))


def test_at_risk_detects_inactive(path):
    db.add_member("Ghost", db.list_plans()[0]["id"],
                  join_date=(date.today() - timedelta(days=25)).isoformat())
    assert any(r["name"] == "Ghost" for r in ai.at_risk_members(14))


import auth


def test_auth_flow(path):
    auth.init_auth()
    assert auth.authenticate("admin", "admin123")["role"] == "admin"
    assert "Home" in auth.ROLE_PAGES["admin"]
    assert "Home" in auth.ROLE_PAGES["trainer"]
    assert auth.authenticate("admin", "wrong") is None
    auth.create_user("Coach1", "secret1", "trainer")
    u = auth.authenticate("coach1", "secret1")
    assert u["role"] == "trainer"
    with pytest.raises(ValueError):
        auth.create_user("coach1", "secret1")
    with pytest.raises(ValueError):
        auth.change_password(u["id"], "bad", "newpass1")
    auth.change_password(u["id"], "secret1", "newpass1")
    assert auth.authenticate("coach1", "newpass1")


def test_cannot_delete_last_admin(path):
    auth.init_auth()
    admin = auth.authenticate("admin", "admin123")
    with pytest.raises(ValueError):
        auth.delete_user(admin["id"])


def test_password_hash_is_salted(path):
    assert auth.hash_password("abc123") != auth.hash_password("abc123")


def test_class_enrollment_capacity_and_cancellation(path):
    class_id = db.create_class(
        "Strength", "Coach",
        (datetime.now() + timedelta(days=1)).isoformat(timespec="minutes"),
        45, 1)
    member_a = db.add_member("A", db.list_plans()[0]["id"])
    member_b = db.add_member("B", db.list_plans()[0]["id"])

    db.enroll_member(class_id, member_a)
    with pytest.raises(ValueError, match="already enrolled"):
        db.enroll_member(class_id, member_a)
    with pytest.raises(ValueError, match="full"):
        db.enroll_member(class_id, member_b)
    assert db.class_roster(class_id)[0]["id"] == member_a

    db.cancel_class_booking(class_id, member_a)
    db.enroll_member(class_id, member_b)
    assert db.class_roster(class_id)[0]["id"] == member_b


def test_class_schedule_rejects_past_start(path):
    with pytest.raises(ValueError, match="future"):
        db.create_class("Old class", "Coach", "2000-01-01T10:00", 30, 10)


def test_password_reset_token_is_one_time(path):
    auth.init_auth()
    user = auth.authenticate("admin", "admin123")
    auth.set_user_email(user["id"], "admin@example.com")
    recipient, token = auth.create_password_reset_token("admin")

    assert recipient == "admin@example.com"
    auth.consume_password_reset_token(token, "changed123")
    assert auth.authenticate("admin", "changed123")
    with pytest.raises(ValueError, match="invalid or expired"):
        auth.consume_password_reset_token(token, "another123")


def test_existing_users_table_gets_recovery_email_column(path):
    with db.get_conn(path) as c:
        c.execute(
            """CREATE TABLE users (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   username TEXT UNIQUE NOT NULL,
                   password_hash TEXT NOT NULL,
                   role TEXT NOT NULL DEFAULT 'trainer',
                   full_name TEXT
               )""")
        c.execute(
            "INSERT INTO users(username,password_hash,role,full_name) VALUES (?,?,?,?)",
            ("legacy", auth.hash_password("secret1"), "trainer", "Legacy User"))

    auth.init_auth()
    assert auth.list_users()[0]["email"] is None


def test_password_reset_email_contains_a_working_link(path, monkeypatch):
    auth.init_auth()
    user = auth.authenticate("admin", "admin123")
    auth.set_user_email(user["id"], "admin@example.com")
    sent_messages = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            assert host == "smtp.example.com"
            assert port == 587

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            pass

        def starttls(self):
            pass

        def send_message(self, message):
            sent_messages.append(message)

    monkeypatch.setattr(auth.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setenv("GYM_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("GYM_SMTP_FROM", "noreply@example.com")
    monkeypatch.setenv("GYM_APP_URL", "https://gym.example.com")
    monkeypatch.setenv("GYM_SMTP_USE_TLS", "true")

    assert auth.request_password_reset("admin")
    message = sent_messages[0]
    link = next(line for line in message.get_content().splitlines() if line.startswith("https://"))
    token = parse_qs(urlsplit(link).query)["reset_token"][0]
    auth.consume_password_reset_token(token, "reset123")
    assert auth.authenticate("admin", "reset123")
