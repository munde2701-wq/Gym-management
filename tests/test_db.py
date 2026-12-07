import os, sys, tempfile
from datetime import date, timedelta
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
    assert "Fees & Payments" not in auth.ROLE_PAGES["trainer"]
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
