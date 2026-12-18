# Deployment project

A Python task tracker for ESOF401. Add tasks in the browser, mark them complete, and watch requests in Prometheus and Grafana. SQLite stores tasks between restarts.

## Submission downloads

- [Download the Microsoft Word report (.docx)](https://github.com/Abdulrahmann9/deployment_project/raw/refs/heads/main/report/Abdulrahman_elsuleyman_20232022853_ESOF401_Final.docx)
- [Download the application code and configuration ZIP](https://github.com/Abdulrahmann9/deployment_project/raw/refs/heads/main/submission/deployment_project_code.zip)
- [Download deployment screenshots and verification evidence](https://github.com/Abdulrahmann9/deployment_project/raw/refs/heads/main/submission/Deployment_Evidence.zip)

The report is a standard Microsoft Word document. Download it and open it in Word; GitHub's file page does not display its document layout. Fill in the department field and check pagination before submission. The code ZIP is the tested source snapshot used for the report, without virtual environments, credentials, databases or these submission downloads.

## Start on Windows

The app can run without Docker. Python 3.12 or later is required for the first setup.

1. Clone or download this repository and open its folder.
2. Double-click **Start.cmd**. The first run creates `.venv` and installs dependencies; internet access is needed for that step.
3. Leave the terminal open and visit **http://localhost:8000**.

You can also run `powershell -ExecutionPolicy Bypass -File .\start.ps1`. No environment activation or permanent execution-policy change is needed. Press Ctrl+C in the terminal to stop the app.

The task page is at `/`, API documentation at `/docs`, health status at `/health`, and metrics at `/metrics`. Running the Python app alone does not start Grafana or Prometheus.

## Run the full stack

Install Docker Desktop with Linux containers and Compose support, start it, and wait for the engine to be ready. On Windows this may require WSL setup and a restart.

From the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Mode Stack
```

This creates a local `.env` password file if one does not exist, builds the app, and starts all services. Stop any standalone app first so port 8000 is free.

| Service | Address | Sign-in |
| --- | --- | --- |
| Task tracker | http://localhost:8000 | None |
| Prometheus | http://localhost:9090 | None |
| Grafana | http://localhost:3000/d/task-tracker | User `admin`; password in `.env` |

For macOS/Linux, or to use Compose directly, copy `.env.example` to `.env`, replace the example password, then run:

```sh
docker compose up --build -d --wait
docker compose ps
```

Ports bind to localhost. This is a local deployment, not a public hosting URL. The task API has no sign-in and is intended for the local demonstration.

## Tests and traffic

After the Windows app setup:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/traffic.py
```

Traffic generation adds and completes 60 tasks over about two minutes, plus intentional 422 and 404 responses. Watch the Grafana dashboard while it runs; rate graphs need at least two scrapes before showing data.

On macOS/Linux, create an environment first:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Browser says connection refused | Start the app and leave its terminal open, or check `docker compose ps`. |
| Python not found | Install Python 3.12 or later and enable PATH. Reopen the terminal. |
| Docker not found | Install Docker Desktop. Use Start.cmd for the app alone in the meantime. |
| Cannot connect to Docker engine | Start Docker Desktop and complete any WSL/restart setup it requests. |
| Port 8000 already in use | Stop the previous Python app or run `docker compose down` before switching modes. |
| Grafana has no data | Generate traffic; check Prometheus Status > Targets for `task-tracker` marked UP. |
| Grafana login fails after changing `.env` | Grafana preserves its initial password in its volume. Changing `.env` does not reset an existing account. |

Inspect container messages with `docker compose logs`. Stop containers with `docker compose down`. Tasks and dashboards survive restarts in named volumes. `docker compose down -v` permanently removes those volumes; use it only to reset your demo data. The standalone app uses `tasks.db` in the project folder, separate from Docker storage.

## Architecture

```mermaid
flowchart LR
  Code[GitHub repository] --> CI[GitHub Actions]
  CI --> Check[Tests and full Compose verification]
  User[Browser] --> App[FastAPI in Docker]
  App --> DB[(SQLite volume)]
  App --> Logs[JSON console logs]
  Prometheus -->|scrape /metrics| App
  Grafana -->|query metrics| Prometheus
```

## Tool choices and configuration

**Docker** packages the app and starts the monitoring services with Compose. It provides a consistent setup instead of installing each service manually. The Dockerfile runs the app under an unprivileged user and keeps its database in a writable volume.

**GitHub Actions** checks every push and pull request without maintaining a separate Jenkins server. CI runs tests, builds the image, starts Compose, and checks task persistence, Prometheus scraping and the provisioned Grafana dashboard. This CI deployment is temporary and stops after verification.

**Prometheus and Grafana** show request rates, response times and errors. Log-search tools such as Loki support a different kind of investigation, while metrics show how this service behaves under traffic. Prometheus scrapes `app:8000` every five seconds. Route labels use templates rather than task IDs to keep the number of metric series bounded.

Grafana loads its data source and dashboard from `monitoring/provisioning`. Dashboard JSON lives in `monitoring/dashboards`, so it appears without manual setup. Credentials stay in `.env`, which Git ignores.

## Assignment evidence

Capture actual results: the task page and health response, a successful GitHub Actions run, the Prometheus target marked UP, the populated Grafana dashboard, and JSON request logs. The project owner appears in the page, health response, logs and dashboard title. Explain the configurations and setup problems in your separate Word report.
