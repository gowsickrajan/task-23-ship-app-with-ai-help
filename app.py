"""Main Flask application for Student Task Manager."""

import os
import secrets
from typing import Any

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

from auth import (
    AuthValidationError,
    DuplicateEmailError,
    authenticate_user,
    login_required,
    register_user,
)
from database import DatabaseError, get_db_connection, init_db, resolve_database_path
from models import (
    TaskValidationError,
    create_task,
    delete_task_for_user,
    get_task_by_id_for_user,
    get_task_counts_for_user,
    list_tasks_for_user,
    toggle_task_status_for_user,
    update_task_for_user,
)

csrf = CSRFProtect()


def _resolve_secret_key(test_config: dict[str, Any] | None) -> str:
    """Load SECRET_KEY from test config or environment without hardcoding production secrets."""
    if test_config and test_config.get("SECRET_KEY"):
        return str(test_config["SECRET_KEY"])

    env_secret = os.getenv("SECRET_KEY")
    if env_secret:
        return env_secret

    if os.getenv("RENDER") or os.getenv("FLASK_ENV") == "production":
        raise RuntimeError(
            "SECRET_KEY environment variable must be set in production."
        )

    # Ephemeral per-process fallback for local development convenience only.
    return secrets.token_hex(32)


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Application factory configuring security, database, CSRF, and routes."""
    app = Flask(__name__)

    db_path = (
        test_config.get("DATABASE_PATH")
        if test_config and test_config.get("DATABASE_PATH")
        else resolve_database_path()
    )

    app.config.from_mapping(
        SECRET_KEY=_resolve_secret_key(test_config),
        DATABASE_PATH=str(db_path),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
        WTF_CSRF_TIME_LIMIT=3600,
    )

    if test_config:
        app.config.update(test_config)

    csrf.init_app(app)
    init_db(app.config["DATABASE_PATH"])

    def _render_dashboard(
        *,
        search_query: str = "",
        status_filter: str = "all",
        edit_task_id: int | None = None,
        status_code: int = 200,
    ) -> tuple[str, int]:
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            tasks = list_tasks_for_user(
                conn,
                g.current_user["id"],
                search_query=search_query,
                status_filter=status_filter,
            )
            counts = get_task_counts_for_user(conn, g.current_user["id"])
            editing_task = (
                get_task_by_id_for_user(conn, edit_task_id, g.current_user["id"])
                if edit_task_id is not None
                else None
            )

        return (
            render_template(
                "dashboard.html",
                user=g.current_user,
                tasks=tasks,
                counts=counts,
                search_query=search_query,
                status_filter=status_filter,
                editing_task=editing_task,
            ),
            status_code,
        )

    @app.route("/", methods=["GET"])
    def home():
        if isinstance(session.get("user_id"), int):
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if isinstance(session.get("user_id"), int):
            return redirect(url_for("dashboard"))

        form_username = ""
        form_email = ""

        if request.method == "POST":
            form_username = request.form.get("username", "")
            form_email = request.form.get("email", "")
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            try:
                with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                    register_user(
                        conn,
                        form_username,
                        form_email,
                        password,
                        confirm_password,
                    )
                flash("Registration successful! Please log in.", "success")
                return redirect(url_for("login"))
            except DuplicateEmailError as exc:
                flash(str(exc), "error")
                return (
                    render_template(
                        "register.html",
                        username=form_username,
                        email=form_email,
                    ),
                    400,
                )
            except AuthValidationError as exc:
                flash(str(exc), "error")
                return (
                    render_template(
                        "register.html",
                        username=form_username,
                        email=form_email,
                    ),
                    400,
                )

        return render_template("register.html", username=form_username, email=form_email)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if isinstance(session.get("user_id"), int):
            return redirect(url_for("dashboard"))

        form_email = ""

        if request.method == "POST":
            form_email = request.form.get("email", "")
            password = request.form.get("password", "")

            try:
                with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                    user = authenticate_user(conn, form_email, password)
            except AuthValidationError as exc:
                flash(str(exc), "error")
                return render_template("login.html", email=form_email), 400

            if user is None:
                flash("Invalid email or password.", "error")
                return render_template("login.html", email=form_email), 401

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("dashboard"))

        return render_template("login.html", email=form_email)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    @app.route("/dashboard", methods=["GET"])
    @login_required
    def dashboard():
        search_query = request.args.get("q", "").strip()
        status_filter = request.args.get("status", "all").strip().lower()
        if status_filter not in {"all", "pending", "completed"}:
            status_filter = "all"

        raw_edit_id = request.args.get("edit", "").strip()
        edit_task_id = int(raw_edit_id) if raw_edit_id.isdigit() else None

        return _render_dashboard(
            search_query=search_query,
            status_filter=status_filter,
            edit_task_id=edit_task_id,
        )

    @app.route("/tasks", methods=["POST"])
    @login_required
    def add_task():
        title = request.form.get("title", "")
        description = request.form.get("description", "")

        try:
            with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                create_task(conn, g.current_user["id"], title, description)
            flash("Task added successfully.", "success")
            return redirect(url_for("dashboard"))
        except TaskValidationError as exc:
            flash(str(exc), "error")
            return _render_dashboard(status_code=400)

    @app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_task(task_id: int):
        if request.method == "GET":
            with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                task = get_task_by_id_for_user(conn, task_id, g.current_user["id"])
            if task is None:
                flash("Task not found or access denied.", "error")
                return redirect(url_for("dashboard")), 404
            return redirect(url_for("dashboard", edit=task_id))

        title = request.form.get("title", "")
        description = request.form.get("description", "")
        status = request.form.get("status", "pending")

        try:
            with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                updated = update_task_for_user(
                    conn,
                    task_id,
                    g.current_user["id"],
                    title,
                    description,
                    status,
                )
        except TaskValidationError as exc:
            flash(str(exc), "error")
            return _render_dashboard(edit_task_id=task_id, status_code=400)

        if updated is None:
            flash("Task not found or access denied.", "error")
            return _render_dashboard(status_code=404)

        flash("Task updated successfully.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
    @login_required
    def toggle_task(task_id: int):
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            toggled = toggle_task_status_for_user(conn, task_id, g.current_user["id"])

        if toggled is None:
            flash("Task not found or access denied.", "error")
            return _render_dashboard(status_code=404)

        status_label = "completed" if toggled["status"] == "completed" else "pending"
        flash(f"Task marked as {status_label}.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/tasks/<int:task_id>/delete", methods=["POST"])
    @login_required
    def delete_task(task_id: int):
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            deleted = delete_task_for_user(conn, task_id, g.current_user["id"])

        if not deleted:
            flash("Task not found or access denied.", "error")
            return _render_dashboard(status_code=404)

        flash("Task deleted.", "success")
        return redirect(url_for("dashboard"))

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error: CSRFError) -> tuple[str, int]:
        flash("Security token missing or expired. Please submit the form again.", "error")
        if isinstance(session.get("user_id"), int):
            return render_template("base.html"), 400
        return render_template("login.html", email=""), 400

    @app.errorhandler(DatabaseError)
    def handle_database_error(_error: DatabaseError) -> tuple[str, int]:
        flash("A temporary database error occurred. Please try again.", "error")
        return render_template("login.html", email=""), 500

    @app.errorhandler(500)
    def handle_internal_error(_error: Exception) -> tuple[str, int]:
        flash("Something went wrong. Please try again later.", "error")
        return render_template("login.html", email=""), 500

    return app


app = create_app()


if __name__ == "__main__":
    debug_enabled = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    port = int(os.getenv("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=debug_enabled)
