import json
import logging
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

app = FastAPI(title="Deployment project")
DB_PATH = os.getenv("DB_PATH", "tasks.db")
OWNER = os.getenv("PROJECT_OWNER", "Abdulrahman elsuleyman")
logger = logging.getLogger("task_tracker")
logging.basicConfig(level=logging.INFO, format="%(message)s")

REQUESTS = Counter("app_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("app_request_duration_seconds", "HTTP request duration", ["route"])


@contextmanager
def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS tasks "
                "(id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0)"
            )
            yield db
    finally:
        # sqlite3's transaction context commits or rolls back, but does not close.
        db.close()


class TaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/tasks")
def list_tasks():
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT * FROM tasks ORDER BY id DESC")]


@app.post("/tasks", status_code=201)
def add_task(task: TaskInput):
    with connect() as db:
        cursor = db.execute("INSERT INTO tasks(title) VALUES (?)", (task.title.strip(),))
        return {"id": cursor.lastrowid, "title": task.title.strip(), "done": 0}


@app.patch("/tasks/{task_id}/complete")
def complete_task(task_id: int):
    with connect() as db:
        cursor = db.execute("UPDATE tasks SET done=1 WHERE id=?", (task_id,))
        if cursor.rowcount == 0:
            raise HTTPException(404, "Task not found")
        return dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())


@app.get("/health")
def health():
    try:
        with connect() as db:
            db.execute("SELECT 1")
        return {"status": "ok", "project": f"{OWNER} deployment_project"}
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "Database unavailable")


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.middleware("http")
async def observe_request(request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        duration = time.perf_counter() - start
        route = getattr(request.scope.get("route"), "path", "unmatched")
        if route != "/metrics":
            REQUESTS.labels(request.method, route, str(status)).inc()
            LATENCY.labels(route).observe(duration)
        level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
        logger.log(level, json.dumps({
            "event": "request",
            "owner": OWNER,
            "level": logging.getLevelName(level),
            "method": request.method,
            "route": route,
            "status": status,
            "duration_seconds": round(duration, 6),
        }))
