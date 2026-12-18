import pytest
from fastapi.testclient import TestClient
from app import main

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(main.app) as client:
        yield client

def test_task_lifecycle(client):
    assert client.get("/tasks").json() == []
    response = client.post("/tasks", json={"title": "Deploy application"})
    assert response.status_code == 201
    task = response.json()
    assert client.patch(f"/tasks/{task['id']}/complete").json()["done"] == 1
    assert len(client.get("/tasks").json()) == 1

@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_invalid_title(client, title):
    assert client.post("/tasks", json={"title": title}).status_code == 422

def test_missing_task(client):
    assert client.patch("/tasks/999/complete").status_code == 404

def test_health(client):
    assert client.get("/health").json()["status"] == "ok"

def test_database_failure(client, monkeypatch):
    def fail():
        raise main.sqlite3.OperationalError("unavailable")
    monkeypatch.setattr(main, "connect", fail)
    assert client.get("/health").status_code == 503
