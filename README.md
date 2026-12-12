# AI Gym Management System

Manage **members, fees, attendance and workout tracking**, with AI-powered insights and a responsive home dashboard.

## Features
- **Members**: add / search / edit / delete, goals, level, BMI
- **Fees**: plans (Monthly → Yearly), renewals, payment history, CSV export, PDF receipts
- **Attendance**: check-in / check-out, expired members blocked, daily log
- **Workout tracking**: log sets/reps/weight, progress charts per exercise
- **Classes**: schedule sessions, manage capacity, enroll active members, and view rosters
- **AI**: personalised workout plans (rule-based; Gemini if `GEMINI_API_KEY` set),
  churn / at-risk detection, renewal reminder text, Q&A assistant over live data
- **Login**: secure login, admin and trainer roles, user management, change password,
  and one-time email password reset links (default admin / admin123)
- **About**: gym overview with the bundled gym artwork; no external image service required
- **Home**: daily check-ins, memberships expiring soon, and shortcuts to common tasks
- **Dashboard**: KPIs, monthly revenue chart, expiring memberships

## Setup
```bash
pip install -r requirements.txt
python seed_data.py          # optional demo data
streamlit run app.py
```
Optional AI: `export GEMINI_API_KEY=your_key`

### Password reset email

Set these environment variables to enable password reset links. Add a recovery
email to each account in **Users → Set recovery email** first. Existing accounts
may be updated by an admin; new accounts can include an email when created.

| Variable | Required | Description |
| --- | --- | --- |
| `GYM_SMTP_HOST` | Yes | SMTP server hostname |
| `GYM_SMTP_FROM` | Yes | Sender address accepted by the SMTP server |
| `GYM_APP_URL` | Yes | Absolute app URL, e.g. `https://gym.example.com` |
| `GYM_SMTP_PORT` | No | SMTP port (default `587`) |
| `GYM_SMTP_USER` | No | SMTP login; set together with the password |
| `GYM_SMTP_PASSWORD` | No | SMTP password or provider app password |
| `GYM_SMTP_USE_TLS` | No | STARTTLS toggle (default `true`) |

Reset links contain a single-use token and expire after one hour. Store SMTP
credentials in the deployment environment, not in source control. The app
returns the same confirmation for unknown accounts and accounts without a
recovery email.

## Tests
```bash
pytest tests/
```

## Structure
```
app.py            Streamlit UI (management pages, classes, and About)
auth.py           Login, roles, PBKDF2 hashing, and password reset emails
theme.py          Gym dark theme + HD vector hero banner
assets/hero.svg   Resolution-independent banner (sharp on HD/4K)
.streamlit/       Theme config
database.py       SQLite schema, class scheduling, and all queries
ai_assistant.py   Planner, churn risk, BMI, assistant
reports.py        PDF receipts
seed_data.py      Demo data
tests/test_db.py  Unit tests
```

## Future ideas
Face/QR check-in, WhatsApp reminders, diet planner, trainer login & roles, Docker deploy.
