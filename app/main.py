"""Expense Tracker API - a small FastAPI project.

Run it:
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs
"""

import os
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas
from .database import Base, SessionLocal, engine, get_db


def seed_demo_data() -> None:
    """Put a few sample expenses in an empty database so the demo is not blank."""
    if os.getenv("SEED_DEMO_DATA", "1") == "0":
        return
    today = date.today()
    samples = [
        ("قهوة الصبح", "35.00", "food", today),
        ("مواصلات", "12.00", "transport", today),
        ("غدا", "85.50", "food", today),
        ("كتاب بايثون", "240.00", "study", today.replace(day=1)),
        ("نت الموبايل", "120.00", "bills", today),
    ]
    with SessionLocal() as db:
        if db.scalar(select(func.count(models.Expense.id))):
            return
        for title, amount, category, spent_on in samples:
            db.add(
                models.Expense(
                    title=title, amount=Decimal(amount), category=category, spent_on=spent_on
                )
            )
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_demo_data()
    yield


app = FastAPI(
    title="Expense Tracker API",
    description="Track your daily expenses and see monthly totals.",
    version="0.1.0",
    lifespan=lifespan,
)


LANDING_PAGE = """
<!doctype html>
<html lang="ar" dir="rtl">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Expense Tracker API</title>
    <style>
      body { font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
             margin: 0; padding: 28px 20px; background: #0f172a; color: #e2e8f0; line-height: 1.7; }
      main { max-width: 640px; margin: 0 auto; }
      h1 { font-size: 1.6rem; margin: 0 0 6px; }
      p.sub { color: #94a3b8; margin: 0 0 22px; }
      a.card { display: block; padding: 16px 18px; margin-bottom: 12px; border-radius: 14px;
               background: #1e293b; color: #e2e8f0; text-decoration: none; border: 1px solid #334155; }
      a.card strong { display: block; font-size: 1.05rem; }
      a.card span { color: #94a3b8; font-size: .9rem; }
      code { background: #1e293b; padding: 2px 6px; border-radius: 6px; font-size: .9em; }
      footer { color: #64748b; font-size: .85rem; margin-top: 24px; }
    </style>
  </head>
  <body>
    <main>
      <h1>Expense Tracker API</h1>
      <p class="sub">FastAPI + SQLite — سجّل مصاريفك وشوف إجمالي الشهر.</p>

      <a class="card" href="/docs">
        <strong>جرّب الـ API من المتصفح ←</strong>
        <span>/docs — كل الـ endpoints جاهزة للتجربة</span>
      </a>
      <a class="card" href="/redoc">
        <strong>شرح الـ API</strong>
        <span>/redoc — نفس الـ endpoints بشكل مستندات</span>
      </a>
      <a class="card" href="/summary?month=2026-11">
        <strong>ملخص الشهر</strong>
        <span>/summary?month=2026-11 — الإجمالي لكل فئة</span>
      </a>

      <footer>
        المشروع على <a href="https://github.com/ahdem205080/expense-tracker-api" style="color:#93c5fd">GitHub</a>.
        النسخة المجانية بتنام بعد 15 دقيقة بدون استخدام، أول فتح بعدها ممكن ياخد حوالي دقيقة.
      </footer>
    </main>
  </body>
</html>
"""


@app.get("/", response_class=HTMLResponse, tags=["health"])
def root():
    return LANDING_PAGE


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}


@app.post(
    "/expenses",
    response_model=schemas.ExpenseOut,
    status_code=status.HTTP_201_CREATED,
    tags=["expenses"],
)
def create_expense(payload: schemas.ExpenseCreate, db: Session = Depends(get_db)):
    expense = models.Expense(**payload.model_dump())
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


@app.get("/expenses", response_model=list[schemas.ExpenseOut], tags=["expenses"])
def list_expenses(
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$", examples=["2026-11"]),
    category: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(models.Expense).order_by(models.Expense.spent_on.desc(), models.Expense.id.desc())
    if month:
        start, end = _month_range(month)
        query = query.where(models.Expense.spent_on >= start, models.Expense.spent_on < end)
    if category:
        query = query.where(models.Expense.category == category)
    return db.scalars(query).all()


@app.get("/expenses/{expense_id}", response_model=schemas.ExpenseOut, tags=["expenses"])
def get_expense(expense_id: int, db: Session = Depends(get_db)):
    expense = db.get(models.Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return expense


@app.delete(
    "/expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["expenses"],
)
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    expense = db.get(models.Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    db.delete(expense)
    db.commit()


@app.get("/summary", response_model=schemas.MonthSummary, tags=["summary"])
def monthly_summary(
    month: str = Query(pattern=r"^\d{4}-\d{2}$", examples=["2026-11"]),
    db: Session = Depends(get_db),
):
    start, end = _month_range(month)
    rows = db.execute(
        select(
            models.Expense.category,
            func.coalesce(func.sum(models.Expense.amount), 0),
            func.count(models.Expense.id),
        )
        .where(models.Expense.spent_on >= start, models.Expense.spent_on < end)
        .group_by(models.Expense.category)
        .order_by(func.sum(models.Expense.amount).desc())
    ).all()

    by_category = [
        schemas.CategoryTotal(category=category, total=total) for category, total, _ in rows
    ]
    return schemas.MonthSummary(
        month=month,
        total=sum((row[1] for row in rows), start=0),
        count=sum(row[2] for row in rows),
        by_category=by_category,
    )


def _month_range(month: str) -> tuple[date, date]:
    """Turn '2026-11' into (2026-11-01, 2026-12-01)."""
    try:
        year, month_number = (int(part) for part in month.split("-"))
        start = date(year, month_number, 1)
    except ValueError:
        raise HTTPException(status_code=422, detail="month must look like YYYY-MM")
    end = date(year + (month_number == 12), month_number % 12 + 1, 1)
    return start, end
