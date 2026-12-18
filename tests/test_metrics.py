from fastapi.testclient import TestClient
from app.main import app

def test_metrics_record_errors_without_unbounded_paths():
    with TestClient(app) as client:
        client.get("/unknown-123")
        response = client.get("/metrics")
        assert response.status_code == 200
        assert 'route="unmatched",status="404"' in response.text
        assert "/unknown-123" not in response.text

def test_metrics_uses_route_templates_and_excludes_scrapes(tmp_path, monkeypatch):
    from app import main
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "tasks.db"))
    with TestClient(app) as client:
        client.patch("/tasks/123456789/complete")
        client.get("/metrics")
        response = client.get("/metrics")
        assert 'route="/tasks/{task_id}/complete",status="404"' in response.text
        assert "123456789" not in response.text
        assert 'route="/metrics"' not in response.text
        assert response.headers["content-type"].count("charset=") == 1
