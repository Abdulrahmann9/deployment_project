"""Generate normal requests and expected errors for the dashboard."""
import time
import httpx

with httpx.Client(base_url="http://localhost:8000") as client:
    for number in range(60):
        response = client.post("/tasks", json={"title": f"Practice deployment {number}"})
        response.raise_for_status()
        client.get("/tasks").raise_for_status()
        client.patch(f"/tasks/{response.json()['id']}/complete").raise_for_status()
        assert client.post("/tasks", json={"title": ""}).status_code == 422
        assert client.patch("/tasks/999999999/complete").status_code == 404
        time.sleep(2)
