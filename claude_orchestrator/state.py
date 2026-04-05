import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from claude_orchestrator.config import Config


class StateEngine:
    def __init__(self, config: Config):
        self.config = config
        config.ensure_dirs()
        self.conn = sqlite3.connect(config.db_path)
        self.conn.row_factory = sqlite3.Row

    def initialize(self) -> None:
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                raw_text TEXT NOT NULL,
                decomposition TEXT,
                screen_context TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                value INTEGER NOT NULL,
                difficulty INTEGER NOT NULL,
                complexity INTEGER NOT NULL,
                priority INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                outcome TEXT,
                error_message TEXT,
                parent_request_id INTEGER REFERENCES requests(id),
                dependencies TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS adjustments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL REFERENCES tasks(id),
                category TEXT NOT NULL,
                field TEXT NOT NULL,
                ai_proposed INTEGER NOT NULL,
                user_set INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
        """)

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def create_task(
        self,
        name: str,
        description: str,
        category: str,
        value: int,
        difficulty: int,
        complexity: int,
        priority: int,
        parent_request_id: int | None,
        dependencies: list[int],
    ) -> int:
        cursor = self.conn.execute(
            """INSERT INTO tasks
               (name, description, category, value, difficulty, complexity,
                priority, parent_request_id, dependencies, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, description, category, value, difficulty, complexity,
             priority, parent_request_id, json.dumps(dependencies), self._now())
        )
        self.conn.commit()
        return cursor.lastrowid

    def get_task(self, task_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if row is None:
            raise ValueError(f"Task {task_id} not found")
        task = dict(row)
        task["dependencies"] = json.loads(task["dependencies"])
        return task

    def update_task_status(self, task_id: int, status: str) -> None:
        updates = {"status": status}
        if status == "running":
            updates["started_at"] = self._now()
        elif status in ("done", "failed"):
            updates["completed_at"] = self._now()

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [task_id]
        self.conn.execute(
            f"UPDATE tasks SET {set_clause} WHERE id = ?", values
        )
        self.conn.commit()

    def complete_task(self, task_id: int, outcome: str) -> None:
        self.conn.execute(
            "UPDATE tasks SET status = 'done', outcome = ?, completed_at = ? WHERE id = ?",
            (outcome, self._now(), task_id)
        )
        self.conn.commit()

    def fail_task(self, task_id: int, error_message: str) -> None:
        self.conn.execute(
            "UPDATE tasks SET status = 'failed', error_message = ?, completed_at = ? WHERE id = ?",
            (error_message, self._now(), task_id)
        )
        self.conn.commit()

    def get_tasks_by_status(self, status: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE status = ? ORDER BY priority DESC", (status,)
        ).fetchall()
        tasks = []
        for row in rows:
            task = dict(row)
            task["dependencies"] = json.loads(task["dependencies"])
            tasks.append(task)
        return tasks

    def create_request(
        self,
        raw_text: str,
        decomposition: list[dict],
        screen_context: dict,
    ) -> int:
        cursor = self.conn.execute(
            """INSERT INTO requests (raw_text, decomposition, screen_context, created_at)
               VALUES (?, ?, ?, ?)""",
            (raw_text, json.dumps(decomposition), json.dumps(screen_context), self._now())
        )
        self.conn.commit()
        return cursor.lastrowid

    def get_request(self, request_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM requests WHERE id = ?", (request_id,)
        ).fetchone()
        if row is None:
            raise ValueError(f"Request {request_id} not found")
        req = dict(row)
        req["decomposition"] = json.loads(req["decomposition"])
        req["screen_context"] = json.loads(req["screen_context"])
        return req

    def record_adjustment(
        self,
        task_id: int,
        category: str,
        field: str,
        ai_proposed: int,
        user_set: int,
    ) -> None:
        self.conn.execute(
            """INSERT INTO adjustments (task_id, category, field, ai_proposed, user_set, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (task_id, category, field, ai_proposed, user_set, self._now())
        )
        self.conn.commit()

    def get_adjustments_by_category(self, category: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM adjustments WHERE category = ? ORDER BY created_at DESC",
            (category,)
        ).fetchall()
        return [dict(row) for row in rows]

    def get_resumable_tasks(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE status IN ('running', 'pending') ORDER BY priority DESC"
        ).fetchall()
        tasks = []
        for row in rows:
            task = dict(row)
            task["dependencies"] = json.loads(task["dependencies"])
            tasks.append(task)
        return tasks

    def close(self) -> None:
        self.conn.close()
