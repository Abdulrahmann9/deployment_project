# Deployment project

A Python task tracker for ESOF401. Tasks are saved in SQLite. Docker runs the app, GitHub Actions checks each push, and Prometheus/Grafana show request activity.

## Run without Docker

Use Python 3.12. From this directory:

```sh
python -m venv .venv
# Windows PowerShell:
.venv/Scripts/Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to create, list and complete tasks.

## Deploy locally

Install Docker with Compose support. Copy `.env.example` to `.env` and replace the example password.

```sh
docker compose up --build -d
docker compose ps
```

Application: http://localhost:8000/docs. Health: http://localhost:8000/health.
Prometheus: http://localhost:9090 (check Status > Targets).
Grafana: http://localhost:3000. Sign in as `admin` using the password in `.env`; open the Task tracker dashboard.

This is a local deployment, not a publicly hosted service. Ports bind to localhost. The API has no authentication and should not be exposed to the internet as-is.

```sh
pip install -r requirements-dev.txt
python scripts/traffic.py
docker compose logs app
docker compose down
```

Traffic generation adds 60 tasks and intentionally produces 422 and 404 responses. Wait at least one minute for rate graphs. Named volumes preserve tasks and monitoring data across restarts. `docker compose down -v` deletes that data. Never commit `.env` or credentials.

## Architecture

```mermaid
flowchart LR
  Code[GitHub repository] --> CI[GitHub Actions: build, test, package]
  CI --> Image[Container image validated in CI]
  User --> App[FastAPI in Docker]
  App --> DB[(SQLite volume)]
  App --> Logs[JSON console logs]
  Prometheus -->|scrape /metrics| App
  Grafana -->|query| Prometheus
```

## Tool choices

Docker makes the app and monitoring services reproducible with a single Compose command. It has broad Compose support and suits this small local stack.
GitHub Actions runs beside the source repository, avoiding a separate Jenkins server. The workflow installs dependencies, checks source, runs tests, builds an image and smoke-tests its health endpoint; it does not deploy to an external host.
Prometheus and Grafana provide request rates, latency and errors in a provisioned dashboard. Logging tools such as Loki would help search messages, but metrics directly show this project's request behavior.

## Configuration notes

The Dockerfile installs pinned dependencies and runs under an unprivileged account. The SQLite path points at the writable persistent volume.
Compose connects services using their service names, while host access is limited to localhost. The Grafana password comes from the environment.
Prometheus scrapes `app:8000` every five seconds. Dashboard rate calculations use one-minute windows; latency uses histogram buckets. Labels use route templates instead of individual task IDs to prevent unlimited metric series.
Grafana provisioning loads the data source and dashboard on startup, so manual dashboard creation is unnecessary.

## Evidence to collect

1. A successful GitHub Actions run showing tests and image build.
2. Swagger UI creating and completing a task and the health response identifying the project owner.
3. Prometheus target marked UP.
4. The Grafana dashboard after running the traffic script, with its owner title visible.
5. JSON request logs including successful requests and warning messages.

The report should explain these configurations in your own words, include actual screenshots and describe problems encountered. No successful deployment or screenshots are claimed by this README. The report and any required assistance disclosure are separate submission work.
