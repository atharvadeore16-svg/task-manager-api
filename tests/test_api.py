import os

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-with-32-plus-characters")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Base.metadata.create_all(engine)
TestSession = sessionmaker(bind=engine)


def override_db():
    with TestSession() as db:
        yield db


app.dependency_overrides[get_db] = override_db
client = TestClient(app)


def login(email):
    client.post("/signup", json={"email": email, "password": "password123"})
    res = client.post("/login", data={"username": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_users_can_only_touch_their_own_tasks():
    a, b = login("a@example.com"), login("b@example.com")
    task = client.post("/tasks", json={"title": "Study"}, headers=a)
    assert task.status_code == 201
    url = f"/tasks/{task.json()['id']}"
    assert client.get(url, headers=b).status_code == 404
    assert client.delete(url, headers=b).status_code == 404
    assert client.put(url, json={"title": "Done", "completed": True}, headers=a).json()["completed"]
    assert client.delete(url, headers=a).status_code == 204
    assert client.get("/tasks", headers=a).json() == []


def test_auth_and_validation():
    assert client.get("/tasks").status_code == 401
    assert client.post("/signup", json={"email": "bad", "password": "1"}).status_code == 422
