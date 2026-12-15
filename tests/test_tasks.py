"""Automated tests for task CRUD, search/filter, validation, and user isolation."""

from database import get_db_connection
from tests.conftest import (
    extract_csrf_token,
    login_user_via_http,
    register_user_via_http,
)


def _create_logged_in_user(client, username: str, email: str, password: str = "PassWord123"):
    register_user_via_http(client, username=username, email=email, password=password)
    login_user_via_http(client, email=email, password=password)
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    return extract_csrf_token(dash.data)


def test_add_view_edit_complete_and_delete_task(app, client) -> None:
    """Authenticated student can create, view, edit, toggle, and delete their task."""
    token = _create_logged_in_user(client, "Ravi", "ravi@college.edu")

    add_res = client.post(
        "/tasks",
        data={
            "csrf_token": token,
            "title": "Finish Flask Assignment",
            "description": "Write unit tests and check CSRF",
        },
        follow_redirects=True,
    )
    assert add_res.status_code == 200
    assert b"Finish Flask Assignment" in add_res.data
    assert b"Write unit tests and check CSRF" in add_res.data

    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        task_id = conn.execute("SELECT id FROM tasks;").fetchone()["id"]

    # Edit task
    edit_page = client.get(f"/tasks/{task_id}/edit", follow_redirects=True)
    assert edit_page.status_code == 200
    assert b"Edit Task" in edit_page.data

    edit_token = extract_csrf_token(edit_page.data)
    update_res = client.post(
        f"/tasks/{task_id}/edit",
        data={
            "csrf_token": edit_token,
            "title": "Finish Flask Assignment v2",
            "description": "Updated description",
            "status": "pending",
        },
        follow_redirects=True,
    )
    assert update_res.status_code == 200
    assert b"Finish Flask Assignment v2" in update_res.data
    assert b"Updated description" in update_res.data

    # Toggle completion
    toggle_token = extract_csrf_token(update_res.data)
    toggle_res = client.post(
        f"/tasks/{task_id}/toggle",
        data={"csrf_token": toggle_token},
        follow_redirects=True,
    )
    assert toggle_res.status_code == 200
    assert b"Task marked as completed." in toggle_res.data

    # Delete task
    del_token = extract_csrf_token(toggle_res.data)
    del_res = client.post(
        f"/tasks/{task_id}/delete",
        data={"csrf_token": del_token},
        follow_redirects=True,
    )
    assert del_res.status_code == 200
    assert b"Task deleted." in del_res.data
    assert b"Finish Flask Assignment v2" not in del_res.data


def test_search_and_status_filters_and_sql_injection_safety(app, client) -> None:
    """Dashboard supports searching by title, filtering by status, and safe wildcard/SQL input."""
    token = _create_logged_in_user(client, "Meena", "meena@college.edu")

    client.post(
        "/tasks",
        data={"csrf_token": token, "title": "Python Lab", "description": ""},
        follow_redirects=True,
    )
    dash = client.get("/dashboard")
    token = extract_csrf_token(dash.data)
    client.post(
        "/tasks",
        data={"csrf_token": token, "title": "SQL Practice", "description": ""},
        follow_redirects=True,
    )

    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        python_task_id = conn.execute(
            "SELECT id FROM tasks WHERE title = 'Python Lab';"
        ).fetchone()["id"]

    token = extract_csrf_token(client.get("/dashboard").data)
    client.post(f"/tasks/{python_task_id}/toggle", data={"csrf_token": token})

    pending_view = client.get("/dashboard?status=pending")
    assert b"SQL Practice" in pending_view.data
    assert b"Python Lab" not in pending_view.data

    completed_view = client.get("/dashboard?status=completed")
    assert b"Python Lab" in completed_view.data
    assert b"SQL Practice" not in completed_view.data

    search_view = client.get("/dashboard?q=Python")
    assert b"Python Lab" in search_view.data
    assert b"SQL Practice" not in search_view.data

    # SQL injection-like input or LIKE wildcard '%' must not return unrelated rows.
    wildcard_view = client.get("/dashboard?q=%")
    assert b"No tasks matched your current search or filter." in wildcard_view.data

    sqli_view = client.get("/dashboard?q=' OR '1'='1")
    assert b"No tasks matched your current search or filter." in sqli_view.data


def test_invalid_task_submissions_rejected(app, client) -> None:
    """Empty titles, overly long titles, and invalid statuses fail with HTTP 400."""
    token = _create_logged_in_user(client, "Karthik", "karthik@college.edu")

    empty_res = client.post(
        "/tasks",
        data={"csrf_token": token, "title": "   ", "description": "Valid"},
    )
    assert empty_res.status_code == 400
    assert b"Task title cannot be empty." in empty_res.data

    long_res = client.post(
        "/tasks",
        data={"csrf_token": token, "title": "x" * 121, "description": ""},
    )
    assert long_res.status_code == 400
    assert b"120 characters or fewer" in long_res.data

    client.post(
        "/tasks",
        data={"csrf_token": token, "title": "Valid Task", "description": ""},
    )
    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        task_id = conn.execute("SELECT id FROM tasks;").fetchone()["id"]

    bad_status = client.post(
        f"/tasks/{task_id}/edit",
        data={
            "csrf_token": token,
            "title": "Valid Task",
            "description": "",
            "status": "unknown_status",
        },
    )
    assert bad_status.status_code == 400
    assert b"pending" in bad_status.data


def test_user_task_isolation_prevents_unauthorized_access_and_modification(app) -> None:
    """User B cannot view, edit, toggle, or delete tasks owned by User A."""
    client_a = app.test_client()
    token_a = _create_logged_in_user(client_a, "User A", "usera@college.edu")

    client_a.post(
        "/tasks",
        data={
            "csrf_token": token_a,
            "title": "User A Private Task",
            "description": "Confidential homework",
        },
    )

    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        task_id = conn.execute("SELECT id FROM tasks;").fetchone()["id"]

    client_b = app.test_client()
    token_b = _create_logged_in_user(client_b, "User B", "userb@college.edu")

    # User B dashboard must not include User A's task.
    dash_b = client_b.get("/dashboard")
    assert b"User A Private Task" not in dash_b.data
    assert b"You have no tasks yet." in dash_b.data

    # User B cannot view edit page, update, toggle, or delete User A's task.
    assert client_b.get(f"/tasks/{task_id}/edit").status_code == 404

    edit_b = client_b.post(
        f"/tasks/{task_id}/edit",
        data={
            "csrf_token": token_b,
            "title": "Hacked Title",
            "description": "Hacked",
            "status": "completed",
        },
    )
    assert edit_b.status_code == 404

    toggle_b = client_b.post(
        f"/tasks/{task_id}/toggle",
        data={"csrf_token": token_b},
    )
    assert toggle_b.status_code == 404

    delete_b = client_b.post(
        f"/tasks/{task_id}/delete",
        data={"csrf_token": token_b},
    )
    assert delete_b.status_code == 404

    # Verify User A's task remains completely untouched.
    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,)).fetchone()
    assert row is not None
    assert row["title"] == "User A Private Task"
    assert row["status"] == "pending"
