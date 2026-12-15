"""Authentication helpers, validation, password hashing, and route protection."""

from functools import wraps
import re
import sqlite3
from typing import Any, Callable

from flask import current_app, flash, g, redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database import DatabaseError, get_db_connection

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
USERNAME_MIN_LENGTH = 2
USERNAME_MAX_LENGTH = 50
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


class AuthValidationError(ValueError):
    """Raised when registration or login credentials fail validation."""


class DuplicateEmailError(AuthValidationError):
    """Raised when attempting to register an already-used email address."""


def validate_username(raw_username: Any) -> str:
    """Validate and normalize a student's display username."""
    if not isinstance(raw_username, str):
        raise AuthValidationError("Username must be valid text.")
    username = " ".join(raw_username.strip().split())
    if len(username) < USERNAME_MIN_LENGTH or len(username) > USERNAME_MAX_LENGTH:
        raise AuthValidationError(
            f"Username must be between {USERNAME_MIN_LENGTH} and {USERNAME_MAX_LENGTH} characters."
        )
    return username


def validate_email(raw_email: Any) -> str:
    """Validate and normalize an email address to lowercase."""
    if not isinstance(raw_email, str):
        raise AuthValidationError("Email address must be valid text.")
    email = raw_email.strip().lower()
    if not email or len(email) > 254 or not EMAIL_REGEX.match(email):
        raise AuthValidationError("Please enter a valid email address.")
    return email


def validate_password(raw_password: Any) -> str:
    """Validate password length and reject blank-only passwords."""
    if not isinstance(raw_password, str):
        raise AuthValidationError("Password must be valid text.")
    if not raw_password.strip():
        raise AuthValidationError("Password cannot be empty or whitespace.")
    if len(raw_password) < PASSWORD_MIN_LENGTH:
        raise AuthValidationError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        )
    if len(raw_password) > PASSWORD_MAX_LENGTH:
        raise AuthValidationError(
            f"Password must be {PASSWORD_MAX_LENGTH} characters or fewer."
        )
    return raw_password


def _safe_user_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Return non-sensitive user fields (never exposes password_hash)."""
    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def register_user(
    conn: sqlite3.Connection,
    raw_username: str,
    raw_email: str,
    raw_password: str,
    confirm_password: str | None = None,
) -> dict[str, Any]:
    """Validate inputs, enforce unique email, hash password, and store user."""
    username = validate_username(raw_username)
    email = validate_email(raw_email)
    password = validate_password(raw_password)

    if confirm_password is not None and password != confirm_password:
        raise AuthValidationError("Passwords do not match.")

    password_hash = generate_password_hash(password)

    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?;",
            (email,),
        ).fetchone()
        if existing is not None:
            raise DuplicateEmailError("An account with that email already exists.")

        with conn:
            cursor = conn.execute(
                """
                INSERT INTO users (username, email, password_hash)
                VALUES (?, ?, ?);
                """,
                (username, email, password_hash),
            )
            user_id = cursor.lastrowid

        row = conn.execute(
            "SELECT id, username, email, created_at FROM users WHERE id = ?;",
            (user_id,),
        ).fetchone()
    except DuplicateEmailError:
        raise
    except sqlite3.IntegrityError as exc:
        raise DuplicateEmailError("An account with that email already exists.") from exc
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to create account right now.") from exc

    if row is None:
        raise DatabaseError("Newly registered user could not be loaded.")
    return _safe_user_dict(row)


def authenticate_user(
    conn: sqlite3.Connection, raw_email: str, raw_password: str
) -> dict[str, Any] | None:
    """Verify email and password hash, returning safe user info if valid."""
    email = validate_email(raw_email)
    if not isinstance(raw_password, str) or not raw_password:
        return None

    try:
        row = conn.execute(
            "SELECT id, username, email, password_hash, created_at FROM users WHERE email = ?;",
            (email,),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to verify login credentials right now.") from exc

    if row is None:
        return None

    if not check_password_hash(row["password_hash"], raw_password):
        return None

    return _safe_user_dict(row)


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> dict[str, Any] | None:
    """Fetch non-sensitive user info by primary key."""
    try:
        row = conn.execute(
            "SELECT id, username, email, created_at FROM users WHERE id = ?;",
            (user_id,),
        ).fetchone()
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to verify session user.") from exc
    return _safe_user_dict(row) if row is not None else None


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated user backed by a valid database record."""

    @wraps(view)
    def wrapped_view(*args: Any, **kwargs: Any) -> Any:
        user_id = session.get("user_id")
        if not isinstance(user_id, int):
            flash("Please log in to access your dashboard.", "error")
            return redirect(url_for("login"))

        db_path = current_app.config.get("DATABASE_PATH")
        with get_db_connection(db_path) as conn:
            user = get_user_by_id(conn, user_id)

        if user is None:
            session.clear()
            flash("Your session is no longer valid. Please log in again.", "error")
            return redirect(url_for("login"))

        g.current_user = user
        return view(*args, **kwargs)

    return wrapped_view
