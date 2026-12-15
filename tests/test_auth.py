"""Automated tests for authentication, CSRF, database initialization, and errors."""

from database import DatabaseError, get_db_connection
from tests.conftest import (
    extract_csrf_token,
    login_user_via_http,
    register_user_via_http,
)


def test_database_tables_initialized_automatically(app) -> None:
    """Creating the app initializes users and tasks tables with foreign keys."""
    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]

    assert {"users", "tasks"}.issubset(tables)
    assert fk_enabled == 1


def test_successful_registration_hashes_password(app, client) -> None:
    """Valid registration succeeds and stores a hashed password (never plain text)."""
    raw_password = "MySecretPassword99"
    res = register_user_via_http(
        client,
        username="Ananya",
        email="Ananya@College.edu",
        password=raw_password,
    )
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]

    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        user = conn.execute(
            "SELECT username, email, password_hash FROM users WHERE email = ?;",
            ("ananya@college.edu",),
        ).fetchone()

    assert user is not None
    assert user["username"] == "Ananya"
    assert user["password_hash"] != raw_password
    assert raw_password not in user["password_hash"]


def test_duplicate_email_rejected(client) -> None:
    """Registering twice with the same email (case-insensitive) fails with 400."""
    first = register_user_via_http(client, email="dup@college.edu")
    assert first.status_code == 302

    second = register_user_via_http(client, email="DUP@college.edu")
    assert second.status_code == 400
    assert b"An account with that email already exists." in second.data


def test_invalid_email_and_password_rejected(client) -> None:
    """Invalid emails, short passwords, and mismatched passwords are rejected."""
    bad_email = register_user_via_http(client, email="invalid-email")
    assert bad_email.status_code == 400
    assert b"Please enter a valid email address." in bad_email.data

    short_pw = register_user_via_http(client, email="ok@college.edu", password="123")
    assert short_pw.status_code == 400
    assert b"at least 8 characters" in short_pw.data

    mismatch_pw = register_user_via_http(
        client,
        email="ok2@college.edu",
        password="StrongPassword1",
        confirm_password="DifferentPassword2",
    )
    assert mismatch_pw.status_code == 400
    assert b"Passwords do not match." in mismatch_pw.data


def test_login_logout_and_incorrect_password(client) -> None:
    """Valid login grants dashboard access; wrong password fails; logout revokes access."""
    register_user_via_http(client)

    wrong_pw = login_user_via_http(client, password="WrongPassword123")
    assert wrong_pw.status_code == 401
    assert b"Invalid email or password." in wrong_pw.data

    unauth_dash = client.get("/dashboard", follow_redirects=False)
    assert unauth_dash.status_code == 302
    assert "/login" in unauth_dash.headers["Location"]

    ok_login = login_user_via_http(client)
    assert ok_login.status_code == 302
    assert "/dashboard" in ok_login.headers["Location"]

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"Your Study Tasks" in dash.data

    csrf_token = extract_csrf_token(dash.data)
    logout_res = client.post(
        "/logout",
        data={"csrf_token": csrf_token},
        follow_redirects=False,
    )
    assert logout_res.status_code == 302
    assert "/login" in logout_res.headers["Location"]

    after_logout = client.get("/dashboard", follow_redirects=False)
    assert after_logout.status_code == 302
    assert "/login" in after_logout.headers["Location"]


def test_unauthorized_dashboard_and_task_post_redirect(client) -> None:
    """Unauthenticated requests cannot reach dashboard or task routes."""
    assert client.get("/dashboard").status_code == 302

    # First obtain a valid CSRF token from /login to verify auth check triggers cleanly.
    login_page = client.get("/login")
    token = extract_csrf_token(login_page.data)
    add_res = client.post(
        "/tasks",
        data={"csrf_token": token, "title": "Unauthorized Task"},
        follow_redirects=False,
    )
    assert add_res.status_code == 302
    assert "/login" in add_res.headers["Location"]


def test_csrf_protection_rejects_missing_token(client) -> None:
    """POST requests missing a valid CSRF token are rejected with 400."""
    res_register = client.post(
        "/register",
        data={
            "username": "NoCsrf",
            "email": "nocsrf@college.edu",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert res_register.status_code == 400
    assert b"Security token missing or expired" in res_register.data


def test_database_error_handled_safely(app, client, monkeypatch) -> None:
    """Unexpected database failures return HTTP 500 without exposing tracebacks."""

    def raise_db_error(*args, **kwargs):
        raise DatabaseError("Simulated internal SQLite failure")

    monkeypatch.setattr("app.authenticate_user", raise_db_error)
    res = login_user_via_http(client)
    assert res.status_code == 500
    assert b"Simulated internal SQLite failure" not in res.data
    assert b"temporary database error" in res.data
