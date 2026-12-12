"""AI Gym Management System - Streamlit UI.  Run: streamlit run app.py"""
from datetime import date, datetime, time, timedelta
import pandas as pd
import streamlit as st
import database as db
import ai_assistant as ai
import auth
from theme import apply_theme, hero
from reports import payment_receipt

st.set_page_config(page_title="AI Gym Management", page_icon="🏋️", layout="wide")
db.init_db()
apply_theme()
auth.init_auth()

MAX_ATTEMPTS = 5


def login_page():
    hero()
    with st.container(key="login_layout"):
        _, mid, _ = st.columns([1, 1.2, 1])
        with mid:
            st.markdown("## 🔐 <span class='accent'>Member</span> Login", unsafe_allow_html=True)
            st.session_state.setdefault("attempts", 0)
            login_tab, signup_tab, forgot_tab = st.tabs(["Login", "Register", "Forgot password"])
            with login_tab:
                if st.session_state.attempts >= MAX_ATTEMPTS:
                    st.error("Too many failed attempts. Refresh the page to try again.")
                else:
                    with st.form("login"):
                        u = st.text_input("Username")
                        p = st.text_input("Password", type="password")
                        if st.form_submit_button("Login"):
                            user = auth.authenticate(u, p)
                            if user:
                                st.session_state.user = user
                                st.session_state.attempts = 0
                                st.rerun()
                            else:
                                st.session_state.attempts += 1
                                st.error(f"Invalid username or password "
                                         f"({MAX_ATTEMPTS - st.session_state.attempts} attempts left)")
            with signup_tab:
                with st.form("signup", clear_on_submit=True):
                    full_name = st.text_input("Full name")
                    username = st.text_input("Choose a username")
                    email = st.text_input("Recovery email")
                    password = st.text_input("Password (min 6 characters)", type="password")
                    confirm = st.text_input("Confirm password", type="password")
                    if st.form_submit_button("Create account"):
                        if password != confirm:
                            st.error("Passwords do not match")
                        else:
                            try:
                                auth.create_user(username, password, "trainer", full_name, email=email)
                                st.success("Account created. Sign in from the Login tab.")
                            except ValueError as ex:
                                st.error(str(ex))
            with forgot_tab:
                st.caption("We'll send a one-time reset link if the account has a recovery email.")
                with st.form("forgot_password", clear_on_submit=True):
                    username = st.text_input("Username")
                    if st.form_submit_button("Send reset link"):
                        try:
                            auth.request_password_reset(username)
                            st.success("If the account has a recovery email, a reset link has been sent.")
                        except RuntimeError as ex:
                            st.error(str(ex))
            st.caption("Default admin: admin / admin123 - change it after first login.")


def password_reset_page(token):
    hero()
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.markdown("## 🔐 Reset password")
        with st.form("reset_password", clear_on_submit=True):
            password = st.text_input("New password (at least 6 characters)", type="password")
            confirm = st.text_input("Confirm new password", type="password")
            if st.form_submit_button("Reset password"):
                if password != confirm:
                    st.error("Passwords do not match.")
                else:
                    try:
                        auth.consume_password_reset_token(token, password)
                        st.query_params.clear()
                        st.success("Password updated. You can now sign in.")
                        if st.button("Return to login"):
                            st.rerun()
                    except ValueError as ex:
                        st.error(str(ex))


reset_token = st.query_params.get("reset_token")
if reset_token:
    password_reset_page(reset_token)
    st.stop()


if "user" not in st.session_state:
    login_page()
    st.stop()

user = st.session_state.user

PAGES = auth.ROLE_PAGES[user["role"]]
if st.session_state.get("navigation_page") not in PAGES:
    st.session_state["navigation_page"] = "Home"
page = st.sidebar.radio("Navigation", PAGES, key="navigation_page")
st.sidebar.divider()
st.sidebar.write(f"👤 **{user['full_name'] or user['username']}** ({user['role']})")
with st.sidebar.expander("Change password"):
    with st.form("chg_pw", clear_on_submit=True):
        old = st.text_input("Current password", type="password")
        new = st.text_input("New password", type="password")
        if st.form_submit_button("Update"):
            try:
                auth.change_password(user["id"], old, new)
                st.success("Password changed")
            except ValueError as ex:
                st.error(str(ex))
if st.sidebar.button("Logout"):
    del st.session_state["user"]
    st.rerun()
st.sidebar.markdown("## 🏋️ <span class='accent'>FitZone</span> AI", unsafe_allow_html=True)
st.sidebar.caption("AI Gym Management System")


def member_picker(label="Member", key=None):
    ms = db.list_members()
    if not ms:
        st.info("No members yet. Add one in the Members page.")
        return None
    opts = {f"{m['name']} (#{m['id']})": m["id"] for m in ms}
    return opts[st.selectbox(label, list(opts), key=key)]


def navigate_to(page_name):
    st.session_state["navigation_page"] = page_name


# ------------------------------------------------------------------ Dashboard
if page == "Dashboard":
    hero()
    st.title("🏋️ Dashboard")
    s = db.dashboard_stats()
    c = st.columns(5)
    c[0].metric("Total members", s["total_members"])
    c[1].metric("Active", s["active_members"])
    c[2].metric("Expired", s["expired_members"])
    c[3].metric("Today's check-ins", s["today_visits"])
    c[4].metric("Revenue (month)", f"Rs {s['month_revenue']:,.0f}")
    left, right = st.columns(2)
    with left:
        st.subheader("Monthly revenue")
        rev = db.monthly_revenue()
        if rev:
            st.bar_chart(pd.DataFrame(rev).set_index("month"))
        else:
            st.caption("No payments yet.")
    with right:
        st.subheader("Expiring in 7 days")
        e = db.expiring_members(7)
        st.dataframe(pd.DataFrame(e)[["name", "phone", "expiry_date"]] if e else pd.DataFrame(),
                     use_container_width=True)

# ------------------------------------------------------------------------ Home
elif page == "Home":
    hero()
    display_name = user["full_name"] or user["username"]
    st.title(f"Welcome back, {display_name}")
    st.caption("Your gym operations, all in one place. Here's what is happening today.")
    stats = db.dashboard_stats()
    metrics = [
        ("Total members", stats["total_members"]),
        ("Active members", stats["active_members"]),
        ("Today's check-ins", stats["today_visits"]),
    ]
    if "Fees & Payments" in PAGES:
        metrics.append(("Revenue this month", f"Rs {stats['month_revenue']:,.0f}"))
    columns = st.columns(len(metrics))
    for column, (label, value) in zip(columns, metrics):
        column.metric(label, value)
    st.subheader("Quick actions")
    actions = [
        ("Manage members", "Members"),
        ("Record attendance", "Attendance"),
        ("Track a workout", "Workout Tracking"),
    ]
    if "Fees & Payments" in PAGES:
        actions.insert(1, ("Renew a membership", "Fees & Payments"))
    action_columns = st.columns(len(actions))
    for column, (label, target) in zip(action_columns, actions):
        column.button(label, key=f"home_{target}", on_click=navigate_to, args=(target,))
    st.divider()
    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Today's check-ins")
        visits = db.attendance_for(day=date.today().isoformat())
        if visits:
            st.dataframe(
                pd.DataFrame(visits)[["name", "check_in", "check_out"]],
                use_container_width=True, hide_index=True)
        else:
            st.caption("No check-ins recorded today.")
    with right:
        st.subheader("Memberships expiring soon")
        expiring = db.expiring_members(7)
        if expiring:
            st.dataframe(
                pd.DataFrame(expiring)[["name", "phone", "expiry_date"]],
                use_container_width=True, hide_index=True)
        else:
            st.caption("No memberships expiring in the next 7 days.")

# -------------------------------------------------------------------- Members
elif page == "Members":
    st.title("👥 Members")
    tab1, tab2 = st.tabs(["All members", "Add member"])
    with tab1:
        search = st.text_input("Search by name or phone")
        ms = db.list_members(search)
        if ms:
            df = pd.DataFrame(ms)[["id", "name", "phone", "plan_name", "goal", "level",
                                   "join_date", "expiry_date", "active"]]
            st.dataframe(df, use_container_width=True)
            st.divider()
            mid = member_picker("Edit / delete member", key="edit_pick")
            if mid:
                m = db.get_member(mid)
                with st.form("edit"):
                    n = st.text_input("Name", m["name"])
                    ph = st.text_input("Phone", m["phone"] or "")
                    goal = st.selectbox("Goal", ai.GOALS, index=ai.GOALS.index(m["goal"]) if m["goal"] in ai.GOALS else 0)
                    lvl = st.selectbox("Level", ai.LEVELS, index=ai.LEVELS.index(m["level"]) if m["level"] in ai.LEVELS else 0)
                    wt = st.number_input("Weight (kg)", value=float(m["weight_kg"] or 0))
                    act = st.checkbox("Active", bool(m["active"]))
                    if st.form_submit_button("Save changes"):
                        db.update_member(mid, name=n, phone=ph, goal=goal, level=lvl,
                                         weight_kg=wt, active=int(act))
                        st.success("Updated"); st.rerun()
                if st.button("🗑️ Delete member", type="secondary"):
                    db.delete_member(mid); st.warning("Deleted"); st.rerun()
        else:
            st.info("No members found.")
    with tab2:
        plans = db.list_plans()
        pmap = {f"{p['name']} - Rs {p['price']:.0f} / {p['duration_days']} days": p["id"] for p in plans}
        with st.form("add_member", clear_on_submit=True):
            c1, c2 = st.columns(2)
            name = c1.text_input("Full name *")
            phone = c2.text_input("Phone")
            email = c1.text_input("Email")
            age = c2.number_input("Age", 10, 90, 25)
            gender = c1.selectbox("Gender", ["Male", "Female", "Other"])
            height = c2.number_input("Height (cm)", 100.0, 230.0, 170.0)
            weight = c1.number_input("Weight (kg)", 30.0, 250.0, 70.0)
            goal = c2.selectbox("Goal", ai.GOALS)
            level = c1.selectbox("Level", ai.LEVELS)
            plan = c2.selectbox("Membership plan", list(pmap))
            if st.form_submit_button("Add member"):
                try:
                    db.add_member(name, pmap[plan], phone, email, age, gender, height, weight, goal, level)
                    st.success(f"{name} added and first payment recorded.")
                except ValueError as ex:
                    st.error(str(ex))

# ----------------------------------------------------------------------- Fees
elif page == "Fees & Payments":
    st.title("💰 Fees & Payments")
    tab1, tab2, tab3 = st.tabs(["Renew membership", "Payment history", "Expired / due"])
    with tab1:
        mid = member_picker(key="renew_pick")
        if mid:
            m = db.get_member(mid)
            st.write(f"Current expiry: **{m['expiry_date']}** ({m['plan_name']})")
            plans = db.list_plans()
            pmap = {f"{p['name']} - Rs {p['price']:.0f}": p["id"] for p in plans}
            plan = st.selectbox("Plan", list(pmap))
            method = st.selectbox("Payment method", ["Cash", "UPI", "Card"])
            if st.button("Record payment & renew"):
                end = db.renew_membership(mid, pmap[plan], method)
                st.success(f"Renewed until {end}")
    with tab2:
        pays = db.list_payments()
        if pays:
            df = pd.DataFrame(pays)
            st.dataframe(df[["id", "name", "amount", "method", "paid_on", "period_end"]], use_container_width=True)
            st.download_button("Download CSV", df.to_csv(index=False), "payments.csv")
            rid = st.selectbox("Receipt for payment #", [p["id"] for p in pays])
            p = next(x for x in pays if x["id"] == rid)
            st.download_button("Download PDF receipt", payment_receipt(p, p["name"]),
                               f"receipt_{rid}.pdf", mime="application/pdf")
        else:
            st.info("No payments yet.")
    with tab3:
        ex = db.expired_members()
        st.dataframe(pd.DataFrame(ex)[["id", "name", "phone", "expiry_date"]] if ex else pd.DataFrame(),
                     use_container_width=True)

# ----------------------------------------------------------------- Attendance
elif page == "Attendance":
    st.title("📅 Attendance")
    mid = member_picker(key="att_pick")
    if mid:
        c1, c2 = st.columns(2)
        if c1.button("✅ Check in"):
            try:
                db.check_in(mid); st.success("Checked in")
            except ValueError as ex:
                st.error(str(ex))
        if c2.button("🚪 Check out"):
            try:
                db.check_out(mid); st.success("Checked out")
            except ValueError as ex:
                st.error(str(ex))
    st.subheader("Today's log")
    rows = db.attendance_for(day=date.today().isoformat())
    st.dataframe(pd.DataFrame(rows)[["name", "check_in", "check_out"]] if rows else pd.DataFrame(),
                 use_container_width=True)
    if mid:
        st.subheader("Selected member history")
        h = db.attendance_for(member_id=mid)
        st.dataframe(pd.DataFrame(h)[["check_in", "check_out"]] if h else pd.DataFrame(),
                     use_container_width=True)

# ------------------------------------------------------------------- Workouts
elif page == "Workout Tracking":
    st.title("💪 Workout Tracking")
    mid = member_picker(key="wk_pick")
    if mid:
        with st.form("log_workout", clear_on_submit=True):
            c = st.columns(4)
            ex = c[0].text_input("Exercise", "Bench Press")
            sets = c[1].number_input("Sets", 1, 20, 3)
            reps = c[2].number_input("Reps", 1, 100, 10)
            wt = c[3].number_input("Weight (kg)", 0.0, 500.0, 20.0, step=2.5)
            notes = st.text_input("Notes")
            if st.form_submit_button("Log workout") and ex.strip():
                db.log_workout(mid, ex.strip(), sets, reps, wt, notes)
                st.success("Logged")
        wk = db.list_workouts(mid)
        if wk:
            df = pd.DataFrame(wk)
            st.dataframe(df[["logged_on", "exercise", "sets", "reps", "weight_kg", "notes"]],
                         use_container_width=True)
            pick = st.selectbox("Progress chart for", sorted(df["exercise"].unique()))
            prog = pd.DataFrame(db.exercise_progress(mid, pick))
            st.line_chart(prog.set_index("logged_on")["max_weight"])

# ---------------------------------------------------------------- AI Insights
elif page == "AI Insights":
    st.title("🤖 AI Insights")
    tab1, tab2 = st.tabs(["Personalised workout plan", "At-risk members (churn)"])
    with tab1:
        mid = member_picker(key="plan_pick")
        if mid:
            m = db.get_member(mid)
            b, cat = ai.bmi(m["weight_kg"], m["height_cm"])
            st.metric("BMI", b if b else "-", cat)
            if st.button("Generate plan"):
                st.text(ai.generate_workout_plan(m))
    with tab2:
        days = st.slider("Flag members inactive for (days)", 7, 45, 14)
        risks = ai.at_risk_members(days)
        if risks:
            st.dataframe(pd.DataFrame(risks), use_container_width=True)
            r = risks[0]
            m = db.get_member(r["id"])
            st.caption("Suggested reminder for the top-risk member:")
            st.code(ai.reminder_message(m["name"], m["expiry_date"]))
        else:
            st.success("No at-risk members. 🎉")

# --------------------------------------------------------------- AI Assistant
elif page == "AI Assistant":
    st.title("💬 AI Assistant")
    st.caption("Try: 'revenue this month', 'who is expiring', 'at-risk members', 'today attendance'")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    for role, text in st.session_state.chat:
        st.chat_message(role).write(text)
    if q := st.chat_input("Ask about your gym..."):
        st.session_state.chat.append(("user", q))
        st.session_state.chat.append(("assistant", ai.ask_assistant(q)))
        st.rerun()

# --------------------------------------------------------------------- Classes
elif page == "Classes":
    st.title("📅 Classes & Scheduling")
    upcoming = db.list_classes()
    if upcoming:
        class_df = pd.DataFrame(upcoming)
        class_df["availability"] = class_df.apply(
            lambda row: f"{row['enrolled']}/{row['capacity']}", axis=1)
        st.dataframe(
            class_df[["name", "trainer", "starts_at", "duration_minutes", "availability", "description"]],
            use_container_width=True, hide_index=True)
    else:
        st.info("No upcoming classes are scheduled.")

    tab_book, tab_roster, tab_add = st.tabs(["Enroll member", "Class roster", "Schedule class"])
    with tab_book:
        if upcoming:
            class_options = {
                f"{item['name']} — {item['starts_at']} ({item['enrolled']}/{item['capacity']})": item["id"]
                for item in upcoming
            }
            selected_class = st.selectbox("Class", list(class_options), key="book_class")
            member_id = member_picker("Member to enroll", key="class_member")
            if member_id and st.button("Enroll member"):
                try:
                    db.enroll_member(class_options[selected_class], member_id)
                    st.success("Member enrolled.")
                    st.rerun()
                except ValueError as ex:
                    st.error(str(ex))
        else:
            st.caption("Schedule a class before enrolling members.")

    with tab_roster:
        if upcoming:
            roster_options = {
                f"{item['name']} — {item['starts_at']}": item["id"] for item in upcoming
            }
            selected_roster = st.selectbox(
                "Class roster", list(roster_options), key="roster_class")
            roster_class = roster_options[selected_roster]
            roster = db.class_roster(roster_class)
            if roster:
                st.dataframe(pd.DataFrame(roster), use_container_width=True, hide_index=True)
                member_options = {f"{item['name']} (#{item['id']})": item["id"] for item in roster}
                selected_member = st.selectbox("Cancel a booking", list(member_options))
                if st.button("Cancel enrollment"):
                    db.cancel_class_booking(roster_class, member_options[selected_member])
                    st.success("Enrollment cancelled.")
                    st.rerun()
            else:
                st.caption("No members are enrolled in this class.")

    with tab_add:
        with st.form("create_class", clear_on_submit=True):
            class_name = st.text_input("Class name")
            trainer_name = st.text_input("Trainer", user["full_name"] or user["username"])
            start_date = st.date_input("Date", value=date.today() + timedelta(days=1))
            start_time = st.time_input("Start time", value=time(18, 0))
            c1, c2 = st.columns(2)
            duration = c1.number_input("Duration (minutes)", min_value=1, max_value=360, value=60)
            capacity = c2.number_input("Capacity", min_value=1, max_value=200, value=15)
            description = st.text_area("Description")
            if st.form_submit_button("Schedule class"):
                try:
                    db.create_class(
                        class_name, trainer_name,
                        datetime.combine(start_date, start_time).isoformat(timespec="minutes"),
                        duration, capacity, description)
                    st.success("Class scheduled.")
                    st.rerun()
                except ValueError as ex:
                    st.error(str(ex))

# ------------------------------------------------------------------------ About
elif page == "About":
    hero()
    st.title("About FitZone AI")
    st.markdown(
        "FitZone AI brings everyday gym operations together in one place. "
        "Manage memberships, track attendance and workouts, schedule group classes, "
        "and use AI-powered insights to help members stay on track.")
    st.subheader("Built for a stronger community")
    st.write(
        "Our goal is to make it easier for gym teams to spend less time on paperwork "
        "and more time supporting members. The gym artwork above is included with the "
        "app, so this page works without an external image service.")

# ---------------------------------------------------------------------- Users
elif page == "Users":
    st.title("🔑 Users")
    tab1, tab2 = st.tabs(["All users", "Add user"])
    with tab1:
        us = auth.list_users()
        st.dataframe(pd.DataFrame(us), use_container_width=True)
        if us:
            user_options = {f"{u['username']} ({u['role']})": u for u in us}
            selected_user = st.selectbox("Set recovery email", list(user_options))
            selected = user_options[selected_user]
            with st.form("set_recovery_email"):
                recovery_email = st.text_input("Recovery email", selected["email"] or "")
                if st.form_submit_button("Save recovery email"):
                    try:
                        auth.set_user_email(selected["id"], recovery_email)
                        st.success("Recovery email updated.")
                        st.rerun()
                    except ValueError as ex:
                        st.error(str(ex))
        opts = {f"{u['username']} ({u['role']})": u["id"] for u in us if u["id"] != user["id"]}
        if opts:
            pick = st.selectbox("Delete user", list(opts))
            if st.button("Delete selected user"):
                try:
                    auth.delete_user(opts[pick]); st.warning("Deleted"); st.rerun()
                except ValueError as ex:
                    st.error(str(ex))
    with tab2:
        with st.form("add_user", clear_on_submit=True):
            un = st.text_input("Username")
            fn = st.text_input("Full name")
            email = st.text_input("Recovery email")
            pw = st.text_input("Password", type="password")
            role = st.selectbox("Role", auth.ROLES)
            if st.form_submit_button("Create user"):
                try:
                    auth.create_user(un, pw, role, fn, email=email); st.success("User created")
                except ValueError as ex:
                    st.error(str(ex))
