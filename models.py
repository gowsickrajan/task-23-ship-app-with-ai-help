"""Task validation and ownership-checked SQLite CRUD operations."""

import sqlite3
from typing import Any

from database import DatabaseError

VALID_STATUSES = {"pending", "completed"}
MAX_TITLE_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 1000


class TaskValidationError(ValueError):
    """Raised when submitted task fields fail server-side validation."""


def validate_task_fields(
    raw_title: Any,
    raw_description: Any = "",
    raw_status: Any = "pending",
) -> tuple[str, str, str]:
    """Validate and normalize task title, description, and status."""
    if not isinstance(raw_title, str):
        raise TaskValidationError("Task title must be valid text.")

    title = " ".join(raw_title.strip().split())
    if not title:
        raise TaskValidationError("Task title cannot be empty.")
    if len(title) > MAX_TITLE_LENGTH:
        raise TaskValidationError(
            f"Task title must be {MAX_TITLE_LENGTH} characters or fewer."
        )

    if raw_description is None:
        description = ""
    elif not isinstance(raw_description, str):
        raise TaskValidationError("Task description must be valid text.")
    else:
        description = raw_description.strip()

    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise TaskValidationError(
            f"Task description must be {MAX_DESCRIPTION_LENGTH} characters or fewer."
        )

    status = str(raw_status).strip().lower() if raw_status is not None else "pending"
    if status not in VALID_STATUSES:
        raise TaskValidationError("Task status must be 'pending' or 'completed'.")

    return title, description, status


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite task row to a plain dictionary."""
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "title": row["title"],
        "description": row["description"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _escape_like(term: str) -> str:
    """Escape SQLite LIKE special characters so user input is matched literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def create_task(
    conn: sqlite3.Connection,
    user_id: int,
    raw_title: str,
    raw_description: str = "",
) -> dict[str, Any]:
    """Insert a new pending task owned by `user_id`."""
    title, description, status = validate_task_fields(
        raw_title, raw_description, "pending"
    )
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (user_id, title, description, status)
                VALUES (?, ?, ?, ?);
                """,
                (user_id, title, description, status),
            )
            task_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?;",
            (task_id, user_id),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to save the task right now.") from exc

    if row is None:
        raise DatabaseError("Created task could not be retrieved.")
    return _row_to_dict(row)


def list_tasks_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    search_query: str = "",
    status_filter: str = "all",
) -> list[dict[str, Any]]:
    """Return tasks belonging only to `user_id`, optionally filtered and searched."""
    sql = "SELECT * FROM tasks WHERE user_id = ?"
    params: list[Any] = [user_id]

    cleaned_status = (status_filter or "all").strip().lower()
    if cleaned_status in VALID_STATUSES:
        sql += " AND status = ?"
        params.append(cleaned_status)

    cleaned_search = (search_query or "").strip()
    if cleaned_search:
        sql += " AND LOWER(title) LIKE LOWER(?) ESCAPE '\\'"
        params.append(f"%{_escape_like(cleaned_search)}%")

    sql += " ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, id DESC;"

    try:
        rows = conn.execute(sql, tuple(params)).fetchall()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to load tasks right now.") from exc

    return [_row_to_dict(row) for row in rows]


def get_task_counts_for_user(conn: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """Return total, pending, and completed counts for `user_id`."""
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END), 0) AS pending,
                COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0) AS completed
            FROM tasks
            WHERE user_id = ?;
            """,
            (user_id,),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to calculate task counts.") from exc

    return {
        "total": int(row["total"]) if row else 0,
        "pending": int(row["pending"]) if row else 0,
        "completed": int(row["completed"]) if row else 0,
    }


def get_task_by_id_for_user(
    conn: sqlite3.Connection, task_id: int, user_id: int
) -> dict[str, Any] | None:
    """Fetch a single task only if it belongs to `user_id`."""
    try:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?;",
            (task_id, user_id),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to look up the requested task.") from exc
    return _row_to_dict(row) if row is not None else None


def update_task_for_user(
    conn: sqlite3.Connection,
    task_id: int,
    user_id: int,
    raw_title: str,
    raw_description: str,
    raw_status: str,
) -> dict[str, Any] | None:
    """Update a task only if owned by `user_id`."""
    title, description, status = validate_task_fields(
        raw_title, raw_description, raw_status
    )
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE tasks
                SET title = ?,
                    description = ?,
                    status = ?,
                    updated_at = datetime('now')
                WHERE id = ? AND user_id = ?;
                """,
                (title, description, status, task_id, user_id),
            )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?;",
            (task_id, user_id),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to update the task right now.") from exc

    return _row_to_dict(row) if row is not None else None


def toggle_task_status_for_user(
    conn: sqlite3.Connection, task_id: int, user_id: int
) -> dict[str, Any] | None:
    """Toggle task status between pending and completed only if owned by `user_id`."""
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE tasks
                SET status = CASE
                        WHEN status = 'pending' THEN 'completed'
                        ELSE 'pending'
                    END,
                    updated_at = datetime('now')
                WHERE id = ? AND user_id = ?;
                """,
                (task_id, user_id),
            )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?;",
            (task_id, user_id),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to change task status.") from exc

    return _row_to_dict(row) if row is not None else None


def delete_task_for_user(
    conn: sqlite3.Connection, task_id: int, user_id: int
) -> bool:
    """Delete a task only if it belongs to `user_id`."""
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM tasks WHERE id = ? AND user_id = ?;",
                (task_id, user_id),
            )
        return cursor.rowcount > 0
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to delete the task right now.") from exc
