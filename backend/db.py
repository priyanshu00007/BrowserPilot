import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "browserpilot.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS missions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal TEXT NOT NULL,
                target_count INTEGER NOT NULL,
                companies_json TEXT NOT NULL,
                report_json TEXT,
                visited_urls_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS playbooks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                goal TEXT NOT NULL,
                urls_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal TEXT NOT NULL,
                target_count INTEGER NOT NULL,
                interval_minutes INTEGER NOT NULL,
                webhook_url TEXT,
                next_run_at TEXT NOT NULL,
                last_run_at TEXT
            )
        """)

def save_mission(goal: str, target_count: int, companies: list, report: dict | None, visited_urls: list[str]) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """INSERT INTO missions (goal, target_count, companies_json, report_json, visited_urls_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                goal,
                target_count,
                json.dumps(companies),
                json.dumps(report) if report else None,
                json.dumps(visited_urls),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        return cur.lastrowid

def list_missions() -> list[dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM missions ORDER BY id DESC LIMIT 30").fetchall()
        return [
            {
                "id": r["id"],
                "goal": r["goal"],
                "target_count": r["target_count"],
                "companies": json.loads(r["companies_json"]),
                "structured_report": json.loads(r["report_json"]) if r["report_json"] else None,
                "visited_urls": json.loads(r["visited_urls_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

def save_playbook(name: str, goal: str, urls: list[str]) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO playbooks (name, goal, urls_json, created_at) VALUES (?, ?, ?, ?)",
            (name, goal, json.dumps(urls), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        return cur.lastrowid

def list_playbooks() -> list[dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM playbooks ORDER BY id DESC").fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "goal": r["goal"],
                "urls": json.loads(r["urls_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

def get_playbook(playbook_id: int) -> dict | None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        r = conn.execute("SELECT * FROM playbooks WHERE id = ?", (playbook_id,)).fetchone()
        if not r:
            return None
        return {"id": r["id"], "name": r["name"], "goal": r["goal"], "urls": json.loads(r["urls_json"])}

def delete_playbook(playbook_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM playbooks WHERE id = ?", (playbook_id,))

def create_schedule(goal: str, target_count: int, interval_minutes: int, webhook_url: str | None) -> int:
    next_run = (datetime.now() + timedelta(minutes=interval_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """INSERT INTO schedules (goal, target_count, interval_minutes, webhook_url, next_run_at)
               VALUES (?, ?, ?, ?, ?)""",
            (goal, target_count, interval_minutes, webhook_url, next_run),
        )
        return cur.lastrowid

def list_schedules() -> list[dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM schedules ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

def get_due_schedules() -> list[dict]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM schedules WHERE next_run_at <= ?", (now_str,)).fetchall()
        return [dict(r) for r in rows]

def mark_schedule_ran(schedule_id: int, interval_minutes: int):
    now = datetime.now()
    next_run = (now + timedelta(minutes=interval_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE schedules SET last_run_at = ?, next_run_at = ? WHERE id = ?",
            (now.strftime("%Y-%m-%d %H:%M:%S"), next_run, schedule_id),
        )

def delete_schedule(schedule_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))

init_db()