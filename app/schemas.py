"""Request and response shapes (validated by Pydantic)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ExpenseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120, examples=["Lunch"])
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2, examples=[85.50])
    category: str = Field(default="other", max_length=50, examples=["food"])
    spent_on: date = Field(examples=["2026-11-29"])


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: Decimal
    category: str
    spent_on: date
    created_at: datetime


class CategoryTotal(BaseModel):
    category: str
    total: Decimal


class MonthSummary(BaseModel):
    month: str
    total: Decimal
    count: int
    by_category: list[CategoryTotal]
