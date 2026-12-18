"""Check the running Compose deployment, including its monitoring connections."""

import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


def request(url, method="GET", data=None, credentials=None, expected=200):
    headers = {}
    if data is not None:
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    if credentials:
        encoded = base64.b64encode(credentials.encode()).decode()
        headers["Authorization"] = f"Basic {encoded}"
    try:
        response = urlopen(Request(url, data=data, headers=headers, method=method), timeout=5)
    except HTTPError as error:
        response = error
    with response:
        body = response.read().decode()
        if response.status != expected:
            raise AssertionError(f"{method} {url}: expected {expected}, received {response.status}: {body[:200]}")
        if "application/json" in response.headers.get("Content-Type", ""):
            return json.loads(body)
        return body


def wait_for(description, check, timeout=90):
    deadline = time.monotonic() + timeout
    last_error = "check returned false"
    while time.monotonic() < deadline:
        try:
            if check():
                print(f"PASS: {description}", flush=True)
                return
        except (OSError, URLError, AssertionError, ValueError, KeyError) as error:
            last_error = str(error)
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {description}: {last_error}")


def grafana_password():
    password = os.getenv("GRAFANA_ADMIN_PASSWORD")
    if password:
        return password
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("GRAFANA_ADMIN_PASSWORD="):
                return line.split("=", 1)[1].strip().strip("\"'")
    raise RuntimeError("Set GRAFANA_ADMIN_PASSWORD in .env or your environment first.")


def query(base_url, expression, credentials=None):
    result = request(base_url + "/api/v1/query?" + urlencode({"query": expression}), credentials=credentials)
    assert result["status"] == "success", result
    return result["data"]["result"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restart-app", action="store_true", help="Restart the app container and confirm that a task survives.")
    parser.add_argument("--report", type=Path, help="Write the successful check results as JSON.")
    args = parser.parse_args()
    app = "http://localhost:8000"
    prometheus = "http://localhost:9090"
    grafana = "http://localhost:3000"
    credentials = "admin:" + grafana_password()
    checks = []

    wait_for("application health", lambda: request(app + "/health")["status"] == "ok")
    assert "app_requests_total" in request(app + "/metrics"), "Metrics endpoint did not expose request counts"
    assert "<html" in request(app + "/").lower(), "Home page did not return HTML"
    checks.extend(["Application health", "Application home page"])
    wait_for("Prometheus scraping the app", lambda: any(float(row["value"][1]) == 1 for row in query(prometheus, 'up{job="task-tracker"}')))

    task = request(app + "/tasks", "POST", {"title": "Deployment verification"}, expected=201)
    completed = request(app + f"/tasks/{task['id']}/complete", "PATCH")
    assert completed["done"] == 1
    assert any(item["id"] == task["id"] for item in request(app + "/tasks"))
    request(app + "/tasks", "POST", {"title": ""}, expected=422)
    request(app + "/tasks/999999999/complete", "PATCH", expected=404)
    checks.append("Create, list and complete tasks; validation and missing-task errors")

    if args.restart_app:
        subprocess.run(["docker", "compose", "restart", "app"], cwd=ROOT, check=True)
        wait_for("application health after restart", lambda: request(app + "/health")["status"] == "ok")
        assert any(item["id"] == task["id"] and item["done"] == 1 for item in request(app + "/tasks")), "Task was lost after restart"
        checks.append("SQLite task survives container restart")

    # Generate fresh observations after any restart, since metric counters reset.
    for _ in range(12):
        request(app + "/tasks")
        request(app + "/tasks", "POST", {"title": ""}, expected=422)
        time.sleep(1)
    wait_for("request metrics reaching Prometheus", lambda: any(float(row["value"][1]) >= 10 for row in query(prometheus, 'sum(app_requests_total{route="/tasks",status="200"})')))
    wait_for("error metrics reaching Prometheus", lambda: any(float(row["value"][1]) >= 10 for row in query(prometheus, 'sum(app_requests_total{status="422"})')))
    wait_for("request-rate dashboard data", lambda: any(float(row["value"][1]) > 0 for row in query(prometheus, 'sum(rate(app_requests_total[1m]))')))
    wait_for("latency dashboard data", lambda: any(float(row["value"][1]) > 0 for row in query(prometheus, 'histogram_quantile(0.95, sum by (le) (rate(app_request_duration_seconds_bucket[1m])))')))
    checks.extend(["Prometheus target is UP", "Request and error counters are scraped"])
    checks.append("Dashboard request-rate and latency queries return data")

    wait_for("Grafana health", lambda: request(grafana + "/api/health")["database"] == "ok")
    dashboard = request(grafana + "/api/dashboards/uid/task-tracker", credentials=credentials)
    panels = dashboard["dashboard"]["panels"]
    assert len(panels) >= 2, "Expected at least two dashboard panels"
    assert "Abdulrahman elsuleyman" in dashboard["dashboard"]["title"]
    source = request(grafana + "/api/datasources/uid/prometheus", credentials=credentials)
    assert source["url"] == "http://prometheus:9090"
    wait_for("Grafana connection to Prometheus", lambda: any(float(row["value"][1]) == 1 for row in query(grafana + "/api/datasources/proxy/uid/prometheus", 'up{job="task-tracker"}', credentials)))
    checks.extend([f"Grafana dashboard provisioned with {len(panels)} panels", "Grafana can query Prometheus"])
    result = {"status": "passed", "checks": checks}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
