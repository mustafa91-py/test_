from __future__ import annotations

import sqlite3
from datetime import datetime

from config import DB_NAME


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            step INTEGER,
            mode TEXT,
            task_id INTEGER,
            action TEXT,
            result TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT,
            lesson TEXT,
            created_at TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS file_cache (
            filename TEXT PRIMARY KEY,
            file_hash TEXT,
            content TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS task_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            task_id INTEGER,
            status TEXT,
            detail TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS package_installs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            command TEXT,
            result TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            step INTEGER,
            summary TEXT
        )
    """)
    conn.commit()
    conn.close()


def log_step(step: int, mode: str, task_id: int | None, action: str, result: str) -> None:
    conn = connect()
    conn.execute(
        """
        INSERT INTO logs(timestamp, step, mode, task_id, action, result)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().isoformat(timespec="seconds"),
            step,
            mode,
            task_id,
            action,
            result,
        ),
    )
    conn.commit()
    conn.close()


def log_task_event(task_id: int, status: str, detail: str = "") -> None:
    conn = connect()
    conn.execute(
        """
        INSERT INTO task_events(timestamp, task_id, status, detail)
        VALUES (?, ?, ?, ?)
        """,
        (
            datetime.now().isoformat(timespec="seconds"),
            task_id,
            status,
            detail,
        ),
    )
    conn.commit()
    conn.close()


def log_summary(step: int, summary: str) -> None:
    conn = connect()
    conn.execute(
        """
        INSERT INTO summaries(timestamp, step, summary)
        VALUES (?, ?, ?)
        """,
        (
            datetime.now().isoformat(timespec="seconds"),
            step,
            summary,
        ),
    )
    conn.commit()
    conn.close()


def log_package_install(command: str, result: str) -> None:
    conn = connect()
    conn.execute(
        """
        INSERT INTO package_installs(timestamp, command, result)
        VALUES (?, ?, ?)
        """,
        (
            datetime.now().isoformat(timespec="seconds"),
            command,
            result,
        ),
    )
    conn.commit()
    conn.close()


def search_memory(keyword: str) -> str:
    conn = connect()
    rows = conn.execute(
        """
        SELECT topic, lesson FROM lessons
        WHERE topic LIKE ? OR lesson LIKE ?
        ORDER BY id DESC LIMIT 10
        """,
        (f"%{keyword}%", f"%{keyword}%"),
    ).fetchall()
    conn.close()

    if not rows:
        return f"No memory found for: {keyword}"

    return "PAST MEMORY:\n" + "\n".join(
        f"- {topic}: {lesson}" for topic, lesson in rows
    )


def learn_new(topic: str, lesson: str) -> str:
    conn = connect()
    conn.execute(
        """
        INSERT INTO lessons(topic, lesson, created_at)
        VALUES (?, ?, ?)
        """,
        (topic, lesson, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()
    return f"Memory saved: {topic}"


def completed_tasks():
    conn = connect()
    rows = conn.execute(
        "SELECT task_id, status, detail FROM task_events ORDER BY id"
    ).fetchall()
    conn.close()
    return rows


def installs():
    conn = connect()
    rows = conn.execute(
        "SELECT timestamp, command, result FROM package_installs ORDER BY id"
    ).fetchall()
    conn.close()
    return rows


def get_file_cache(filename: str, file_hash: str):
    conn = connect()
    row = conn.execute(
        """
        SELECT content FROM file_cache
        WHERE filename = ? AND file_hash = ?
        """,
        (filename, file_hash),
    ).fetchone()
    conn.close()
    return row[0] if row else None


def set_file_cache(filename: str, file_hash: str, content: str) -> None:
    conn = connect()
    conn.execute(
        """
        REPLACE INTO file_cache(filename, file_hash, content)
        VALUES (?, ?, ?)
        """,
        (filename, file_hash, content),
    )
    conn.commit()
    conn.close()
