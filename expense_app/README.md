# 💰 ExpenseTrack — FastAPI

A full-stack, mobile-responsive Expense Tracker with **per-user authentication** built on FastAPI + SQLite.

---

## Features
- ✅ **User Registration & Login** — JWT-based auth, each user sees only their own data
- ✅ **Add / Edit / Delete** expenses
- ✅ **Category breakdown** — animated donut chart
- ✅ **Filter** by category, month, year
- ✅ **Stats** — total spent, this month, top category
- ✅ **Mobile responsive** — bottom nav, swipe-friendly layout
- ✅ **Persistent** — SQLite DB auto-created on first run
- ✅ **Interactive Swagger docs** at `/docs`

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the server
uvicorn main:app --reload

# 3. Open browser
http://localhost:8000
```

---

## Project Structure

```
expense_app/
├── main.py              ← FastAPI app (auth + expenses API)
├── requirements.txt     ← Python dependencies
├── expense_tracker.db   ← SQLite DB (auto-created)
└── templates/
    └── index.html       ← Full frontend (HTML + CSS + JS)
```

---

## API Endpoints

### Auth
| Method | Endpoint              | Description           |
|--------|-----------------------|-----------------------|
| POST   | `/api/auth/register`  | Create new account    |
| POST   | `/api/auth/login`     | Login → get JWT token |
| GET    | `/api/auth/me`        | Get current user info |

### Expenses (JWT required)
| Method | Endpoint                 | Description                  |
|--------|--------------------------|------------------------------|
| GET    | `/api/expenses`          | List my expenses (filterable)|
| POST   | `/api/expenses`          | Add new expense              |
| PUT    | `/api/expenses/{id}`     | Update my expense            |
| DELETE | `/api/expenses/{id}`     | Delete my expense            |
| GET    | `/api/summary`           | My stats + category totals   |

### Query Params for GET `/api/expenses`
- `category` — e.g. `Food`, `Transport`
- `month` — 1–12
- `year` — e.g. `2025`

---

## Security Notes

- Passwords are **bcrypt hashed** — never stored in plain text
- JWTs expire after **24 hours**
- Each user can only access **their own** expenses (enforced server-side)
- Change `SECRET_KEY` in production via environment variable:
  ```bash
  SECRET_KEY=your_strong_secret uvicorn main:app --reload
  ```

---

## Interactive API Docs

Visit `http://localhost:8000/docs` for Swagger UI.
