import pytest
import json
import logging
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

def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<form id="task-form">' in response.text

def test_tasks_survive_new_client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "nested" / "tasks.db"))
    with TestClient(main.app) as first:
        task = first.post("/tasks", json={"title": "Keep this task"}).json()
        assert first.patch(f"/tasks/{task['id']}/complete").status_code == 200
    with TestClient(main.app) as second:
        assert second.get("/tasks").json() == [dict(task, done=1)]

def test_task_title_is_stored_as_data(client):
    title = "Robert'); DROP TABLE tasks;-- <script>alert(1)</script>"
    response = client.post("/tasks", json={"title": title})
    assert response.status_code == 201
    assert client.get("/tasks").json()[0]["title"] == title

def test_unwritable_database_directory_returns_unhealthy(client, monkeypatch):
    def fail():
        raise PermissionError("Cannot create data directory")
    monkeypatch.setattr(main, "connect", fail)
    assert client.get("/health").status_code == 503

def test_request_logs_cover_success_warning_and_error(client, monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger="task_tracker"):
        client.get("/health")
        client.patch("/tasks/999/complete")
        def fail():
            raise main.sqlite3.OperationalError("unavailable")
        monkeypatch.setattr(main, "connect", fail)
        client.get("/health")
    entries = [json.loads(record.message) for record in caplog.records if record.name == "task_tracker"]
    assert [(entry["status"], entry["level"]) for entry in entries] == [
        (200, "INFO"), (404, "WARNING"), (503, "ERROR")
    ]
    assert all(entry["owner"] and entry["duration_seconds"] >= 0 for entry in entries)

def test_database_connection_is_closed_after_transaction(client):
    with main.connect() as db:
        assert db.execute("SELECT 1").fetchone()[0] == 1
    with pytest.raises(main.sqlite3.ProgrammingError, match="closed"):
        db.execute("SELECT 1")
