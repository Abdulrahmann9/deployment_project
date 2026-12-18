from fastapi.testclient import TestClient
from app.main import app

def test_metrics_record_errors_without_unbounded_paths():
    with TestClient(app) as client:
        client.get("/unknown-123")
        response = client.get("/metrics")
        assert response.status_code == 200
        assert 'route="unmatched",status="404"' in response.text
        assert "/unknown-123" not in response.text
