# Expense Tracker API

A small REST API built with **FastAPI**, **SQLAlchemy** and **SQLite** to track daily
expenses and see monthly totals per category.

## What it does

| Method | Path | What it does |
| ------ | ---- | ------------ |
| GET | `/` | Health check |
| POST | `/expenses` | Add an expense |
| GET | `/expenses?month=2026-11&category=food` | List expenses (filters optional) |
| GET | `/expenses/{id}` | Get one expense |
| DELETE | `/expenses/{id}` | Delete one expense |
| GET | `/summary?month=2026-11` | Total for the month, split by category |

Interactive docs are generated automatically at `/docs`.

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs and try the endpoints from the page.

## Example

```bash
curl -X POST http://127.0.0.1:8000/expenses \
  -H "Content-Type: application/json" \
  -d '{"title":"Lunch","amount":85.50,"category":"food","spent_on":"2026-11-29"}'

curl "http://127.0.0.1:8000/summary?month=2026-11"
```

```json
{
  "month": "2026-11",
  "total": "85.50",
  "count": 1,
  "by_category": [{"category": "food", "total": "85.50"}]
}
```

## Tests

```bash
pytest -q
```

## Project layout

```
app/
  main.py       routes and app setup
  models.py     database table
  schemas.py    request/response shapes
  database.py   engine and session
tests/
  test_expenses.py
```

## Ideas for next steps

- Add users and login (JWT)
- Monthly budget limit with a warning
- Export a month to CSV
- Deploy on Render or Railway

---

## بالعربي

مشروع صغير لتتبع المصروفات: تضيف مصروف، تشوف مصاريف الشهر، وتشوف الإجمالي لكل فئة
(أكل، مواصلات، ...). شغّله بالأوامر اللي فوق، وافتح `/docs` لتجربة الـ API من المتصفح.

## Live demo

Deployed on Render (free plan): <https://expense-tracker-api.onrender.com>

The free instance sleeps after 15 minutes without traffic, so the first open
can take about a minute. The free plan also has no persistent disk, so data
resets when the service restarts; a few sample expenses are added at startup
so the demo is never empty.

To deploy your own copy, `render.yaml` in this repo describes the whole
service. On Render choose **New > Blueprint**, connect this repository and
apply.
