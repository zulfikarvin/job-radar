"""SQLite persistence layer for job-radar."""

import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path("data/jobs.db")

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS jobs_seen (
    job_id      TEXT PRIMARY KEY,
    source      TEXT,
    company     TEXT,
    title       TEXT,
    location    TEXT,
    url         TEXT,
    first_seen  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    score       INTEGER,
    reasoning   TEXT,
    applied     BOOLEAN DEFAULT 0
);
"""


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    """Create the database and table if they don't exist."""
    with _connect() as conn:
        conn.execute(_CREATE_TABLE)
    print(f"[db] Initialised database at {DB_PATH}")


def is_seen(job_id: str) -> bool:
    """Return True if this job_id is already in the database."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM jobs_seen WHERE job_id = ?", (job_id,)
        ).fetchone()
    return row is not None


def mark_seen(job: dict[str, Any], score_result: dict[str, Any]) -> None:
    """Insert a job and its score into the database.

    Safe to call multiple times — uses INSERT OR IGNORE so duplicates
    within the same run don't raise an error.
    """
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO jobs_seen
                (job_id, source, company, title, location, url, score, reasoning)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job.get("id", ""),
                job.get("source", ""),
                job.get("company", ""),
                job.get("title", ""),
                job.get("location", ""),
                job.get("url", ""),
                score_result.get("score", 0),
                score_result.get("reasoning", ""),
            ),
        )
