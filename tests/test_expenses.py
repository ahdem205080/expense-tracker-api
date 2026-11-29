"""Tests for the Expense Tracker API."""

import os

os.environ["SEED_DEMO_DATA"] = "0"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def add(client, title, amount, category, spent_on):
    response = client.post(
        "/expenses",
        json={"title": title, "amount": amount, "category": category, "spent_on": spent_on},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_create_and_read_expense(client):
    created = add(client, "Lunch", "85.50", "food", "2026-11-29")
    assert created["title"] == "Lunch"
    assert created["amount"] == "85.50"

    response = client.get(f"/expenses/{created['id']}")
    assert response.status_code == 200
    assert response.json()["category"] == "food"


def test_rejects_zero_or_negative_amount(client):
    response = client.post(
        "/expenses",
        json={"title": "Bad", "amount": "0", "category": "other", "spent_on": "2026-11-29"},
    )
    assert response.status_code == 422


def test_list_filters_by_month(client):
    add(client, "Lunch", "85.50", "food", "2026-11-29")
    add(client, "Bus", "10", "transport", "2026-11-02")
    add(client, "Old book", "200", "study", "2026-10-15")

    november = client.get("/expenses", params={"month": "2026-11"}).json()
    assert len(november) == 2
    assert {item["title"] for item in november} == {"Lunch", "Bus"}


def test_monthly_summary_groups_by_category(client):
    add(client, "Lunch", "85.50", "food", "2026-11-29")
    add(client, "Coffee", "14.50", "food", "2026-11-28")
    add(client, "Bus", "10", "transport", "2026-11-02")

    summary = client.get("/summary", params={"month": "2026-11"}).json()
    assert summary["month"] == "2026-11"
    assert summary["count"] == 3
    assert summary["total"] == "110.00"
    assert summary["by_category"][0] == {"category": "food", "total": "100.00"}


def test_delete_expense(client):
    created = add(client, "Lunch", "85.50", "food", "2026-11-29")
    assert client.delete(f"/expenses/{created['id']}").status_code == 204
    assert client.get(f"/expenses/{created['id']}").status_code == 404


def test_missing_expense_returns_404(client):
    assert client.get("/expenses/9999").status_code == 404
