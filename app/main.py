"""Expense Tracker API - a small FastAPI project.

Run it:
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas
from .database import Base, engine, get_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Expense Tracker API",
    description="Track your daily expenses and see monthly totals.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/", tags=["health"])
def root():
    return {"name": "Expense Tracker API", "docs": "/docs"}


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
