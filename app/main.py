import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Deployment project")
DB_PATH = os.getenv("DB_PATH", "tasks.db")

def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0)")
    return db

class TaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")

@app.get("/tasks")
def list_tasks():
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT * FROM tasks ORDER BY id")]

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
