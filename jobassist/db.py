"""SQLite tracker. Status: new -> skipped | low | shortlisted -> applied."""
import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  url TEXT UNIQUE NOT NULL,
  source TEXT, company TEXT, title TEXT, location TEXT, description TEXT,
  status TEXT DEFAULT 'new',
  score INTEGER, verdict TEXT, gaps TEXT, cover_note TEXT, note TEXT,
  found_at TEXT, applied_at TEXT
)
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute(SCHEMA)
    return db


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def add_job(db, job: dict) -> bool:
    """Insert a job; False if this URL is already known."""
    cur = db.execute(
        "INSERT OR IGNORE INTO jobs (url, source, company, title, location, description, found_at)"
        " VALUES (:url, :source, :company, :title, :location, :description, :found_at)",
        {"company": "", "location": "", "description": "", **job, "found_at": now()},
    )
    db.commit()
    return cur.rowcount == 1


def update(db, job_id: int, **fields) -> None:
    # Column names come from this program, never from job data.
    sets = ", ".join(f"{k} = ?" for k in fields)
    db.execute(f"UPDATE jobs SET {sets} WHERE id = ?", (*fields.values(), job_id))
    db.commit()


def mark_applied(db, job_id: int, note: str) -> None:
    update(db, job_id, status="applied", applied_at=now(), note=note)


def applied_today(db) -> int:
    return db.execute(
        "SELECT COUNT(*) FROM jobs WHERE applied_at LIKE ?", (now()[:10] + "%",)
    ).fetchone()[0]
