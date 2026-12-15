"""Shared pytest fixtures and helpers for Student Task Manager tests."""

from pathlib import Path
import re
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app


def extract_csrf_token(html_bytes: bytes) -> str:
    """Extract the hidden Flask-WTF CSRF token from rendered HTML."""
    html = html_bytes.decode("utf-8")
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match is not None, "Expected csrf_token hidden field in HTML"
    return match.group(1)


@pytest.fixture()
def app(tmp_path: Path):
    """Create a fresh Flask app configured with an isolated temporary SQLite DB."""
    test_db = tmp_path / "test_student_tasks.db"
    flask_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-secret-key-for-pytest",
            "DATABASE_PATH": str(test_db),
            "WTF_CSRF_ENABLED": True,
        }
    )
    yield flask_app


@pytest.fixture()
def client(app):
    """Return a Flask test client for making HTTP requests."""
    return app.test_client()


def register_user_via_http(
    client,
    *,
    username: str = "Ananya Raman",
    email: str = "ananya@college.edu",
    password: str = "StrongPass123",
    confirm_password: str | None = None,
):
    """GET /register for CSRF token and POST registration form."""
    get_res = client.get("/register")
    token = extract_csrf_token(get_res.data)
    return client.post(
        "/register",
        data={
            "csrf_token": token,
            "username": username,
            "email": email,
            "password": password,
            "confirm_password": password if confirm_password is None else confirm_password,
        },
        follow_redirects=False,
    )


def login_user_via_http(
    client,
    *,
    email: str = "ananya@college.edu",
    password: str = "StrongPass123",
):
    """GET /login for CSRF token and POST login form."""
    get_res = client.get("/login")
    token = extract_csrf_token(get_res.data)
    return client.post(
        "/login",
        data={
            "csrf_token": token,
            "email": email,
            "password": password,
        },
        follow_redirects=False,
    )
