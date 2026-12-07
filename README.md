# AI Gym Management System

Manage **members, fees, attendance and workout tracking**, with AI-powered insights and a responsive home dashboard.

## Features
- **Members**: add / search / edit / delete, goals, level, BMI
- **Fees**: plans (Monthly → Yearly), renewals, payment history, CSV export, PDF receipts
- **Attendance**: check-in / check-out, expired members blocked, daily log
- **Workout tracking**: log sets/reps/weight, progress charts per exercise
- **AI**: personalised workout plans (rule-based; Gemini if `GEMINI_API_KEY` set),
  churn / at-risk detection, renewal reminder text, Q&A assistant over live data
- **Login**: secure login, admin and trainer roles, user management, change password (default admin / admin123)
- **Home**: daily overview, expiring memberships, and shortcuts into common tasks
- **Dashboard**: KPIs, monthly revenue chart, expiring memberships

## Setup
```bash
pip install -r requirements.txt
python seed_data.py          # optional demo data
streamlit run app.py
```
Optional AI: `export GEMINI_API_KEY=your_key`

## Tests
```bash
pytest tests/
```

## Structure
```
app.py            Streamlit UI (Home plus role-based management pages)
auth.py           Login, roles (admin/trainer), PBKDF2 hashing
theme.py          Gym dark theme + HD vector hero banner
assets/hero.svg   Resolution-independent banner (sharp on HD/4K)
.streamlit/       Theme config
database.py       SQLite schema + all queries
ai_assistant.py   Planner, churn risk, BMI, assistant
reports.py        PDF receipts
seed_data.py      Demo data
tests/test_db.py  Unit tests
```

## Future ideas
Face/QR check-in, WhatsApp reminders, diet planner, trainer login & roles, Docker deploy.
