"""SQLite database configuration, connection handling, and schema initialization."""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "instance" / "student_tasks.db"


class DatabaseError(RuntimeError):
    """Raised when an unexpected SQLite database failure occurs."""


def resolve_database_path(db_path: str | Path | None = None) -> Path:
    """Resolve the SQLite database file path from argument or DATABASE_PATH env var."""
    configured = db_path or os.getenv("DATABASE_PATH")
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            path = BASE_DIR / path
        return path
    return DEFAULT_DB_PATH


@contextmanager
def get_db_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Open a safe SQLite connection with foreign-key enforcement enabled."""
    target_path = resolve_database_path(db_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(str(target_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to access the task database.") from exc
    finally:
        if conn is not None:
            conn.close()


def init_db(db_path: str | Path | None = None) -> Path:
    """Initialize required SQLite tables if they do not already exist."""
    target_path = resolve_database_path(db_path)
    with get_db_connection(target_path) as conn:
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL,
                        email TEXT NOT NULL UNIQUE,
                        password_hash TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT (datetime('now'))
                    );
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        title TEXT NOT NULL,
                        description TEXT NOT NULL DEFAULT '',
                        status TEXT NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending', 'completed')),
                        created_at TEXT NOT NULL DEFAULT (datetime('now')),
                        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                    );
                    """
                )
        except sqlite3.Error as exc:
            raise DatabaseError("Failed to initialize database tables.") from exc
    return target_path
