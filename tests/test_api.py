import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False)


def override_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_db] = override_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def auth_headers(client, email="a@example.com"):
    client.post("/auth/register", json={"email": email, "password": "password123"})
    r = client.post("/auth/login", data={"username": email, "password": "password123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_register_login_and_duplicate(client):
    h = auth_headers(client)
    assert client.get("/auth/me", headers=h).json()["email"] == "a@example.com"
    r = client.post("/auth/register", json={"email": "a@example.com", "password": "password123"})
    assert r.status_code == 409


def test_wrong_password_and_no_token(client):
    auth_headers(client)
    r = client.post("/auth/login", data={"username": "a@example.com", "password": "wrongpass1"})
    assert r.status_code == 401
    assert client.get("/tasks").status_code == 401


def test_task_crud(client):
    h = auth_headers(client)
    t = client.post("/tasks", json={"title": "Write docs", "priority": "high"}, headers=h).json()
    assert t["status"] == "todo"
    r = client.patch(f"/tasks/{t['id']}", json={"status": "done"}, headers=h)
    assert r.json()["status"] == "done"
    assert client.delete(f"/tasks/{t['id']}", headers=h).status_code == 204
    assert client.get(f"/tasks/{t['id']}", headers=h).status_code == 404


def test_filter_search_pagination_stats(client):
    h = auth_headers(client)
    for i in range(5):
        client.post("/tasks", json={"title": f"Task {i}", "priority": "low" if i % 2 else "high"}, headers=h)
    client.post("/tasks", json={"title": "Buy milk", "due_date": "2000-01-01"}, headers=h)
    assert client.get("/tasks?priority=low", headers=h).json()["total"] == 2
    assert client.get("/tasks?q=milk", headers=h).json()["total"] == 1
    page = client.get("/tasks?size=2&page=2", headers=h).json()
    assert len(page["items"]) == 2 and page["total"] == 6
    s = client.get("/tasks/stats", headers=h).json()
    assert s["total"] == 6 and s["overdue"] == 1


def test_users_cannot_see_each_others_tasks(client):
    h1 = auth_headers(client, "one@example.com")
    h2 = auth_headers(client, "two@example.com")
    t = client.post("/tasks", json={"title": "Private"}, headers=h1).json()
    assert client.get(f"/tasks/{t['id']}", headers=h2).status_code == 404
    assert client.get("/tasks", headers=h2).json()["total"] == 0
