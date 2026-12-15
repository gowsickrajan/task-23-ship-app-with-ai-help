# AI Usage Log (`AI_USAGE_LOG.md`)

This document records honestly how AI assisted during **Task 23 – Ship an App with AI Help**, what I reviewed and verified directly, actual `pytest` results, and remaining manual tasks.

---

## 1. Files AI Helped Generate

AI assisted in generating the initial codebase, templates, tests, and documentation inside `E:\ai\Task 23`:
- Application modules: [`app.py`](app.py), [`auth.py`](auth.py), [`database.py`](database.py), [`models.py`](models.py)
- Templates & static assets: [`templates/base.html`](templates/base.html), [`templates/login.html`](templates/login.html), [`templates/register.html`](templates/register.html), [`templates/dashboard.html`](templates/dashboard.html), [`static/style.css`](static/style.css), [`static/script.js`](static/script.js)
- Configuration & tests: [`requirements.txt`](requirements.txt), [`Procfile`](Procfile), [`.env.example`](.env.example), [`.gitignore`](.gitignore), [`tests/conftest.py`](tests/conftest.py), [`tests/test_auth.py`](tests/test_auth.py), [`tests/test_tasks.py`](tests/test_tasks.py)
- Documentation: [`README.md`](README.md) and this log

*(I do not claim to have manually written AI-generated boilerplate from scratch; AI acted as an implementation partner while every feature, security rule, and test was verified.)*

---

## 2. Features Implemented with AI Assistance

- Multi-user authentication (`/register`, `/login`, `POST /logout`) with Werkzeug password hashing and session management.
- Automatic SQLite schema creation (`users` and `tasks` with foreign keys and status `CHECK` constraint) and configurable `DATABASE_PATH`.
- Task CRUD (`/tasks`, `/tasks/<id>/edit`, `/tasks/<id>/toggle`, `/tasks/<id>/delete`) with title search, status filtering, and summary counters.
- Flask-WTF `CSRFProtect` across all forms, accessible responsive layout, and delete confirmation JavaScript.

---

## 3. Parts Reviewed, Checked, and Refined

1. **Production `SECRET_KEY` handling ([`app.py`](app.py)):** Verified no hardcoded fallback secret string was left for production—added an explicit check raising `RuntimeError` if `RENDER` or `FLASK_ENV=production` is set without `SECRET_KEY`, using `secrets.token_hex(32)` only for ephemeral local dev.
2. **CSRF Error Response ([`app.py`](app.py)):** Updated `@app.errorhandler(CSRFError)` after inspection so authenticated users hitting a CSRF error receive HTTP `400` (`base.html` with flash alert) rather than a `400` redirect response.
3. **Search Wildcard & SQL Injection Safety ([`models.py`](models.py)):** Checked `list_tasks_for_user()` to confirm `?` parameterization and `ESCAPE '\'` escaping of `%`, `_`, and `\` in title search queries.
4. **Session & Deletion Ownership ([`auth.py`](auth.py), [`models.py`](models.py)):** Confirmed `session.clear()` runs on login and logout, `@login_required` verifies the user still exists in SQLite, and every read/update/toggle/delete includes `AND user_id = ?`.

---

## 4. Verification Summary

### Registration & Login Verification
- Tested via `tests/test_auth.py` with Flask test client and real CSRF tokens:
  - Confirmed registration hashes passwords via Werkzeug (`password_hash != raw_password`), normalizes emails, rejects duplicate emails (`400`), rejects invalid emails/short passwords/mismatches (`400`), rejects wrong login passwords (`401`), enforces `@login_required` (`302 -> /login`), and revokes dashboard access after `POST /logout`.

### Database Operations Verification
- Verified automatic creation of `users` and `tasks` tables with `PRAGMA foreign_keys = ON` in isolated temp SQLite files (`tests/test_auth.py`), plus simulated `DatabaseError` returning safe HTTP `500` without leaking internal errors.
- Verified fresh standalone startup (`app.py` on `PORT=5023` with temporary `DATABASE_PATH`) initialized the SQLite file automatically and served `/login`, `/register`, `static/style.css`, and `static/script.js` with HTTP `200`.

### Task Management & Security Verification
- Tested in `tests/test_tasks.py`:
  - Full add, view, edit, toggle complete/pending, and delete flow.
  - Status filters (`pending`, `completed`), title search, wildcard `%` escaping, and SQL injection-style input (`' OR '1'='1`).
  - Cross-user isolation (`User B` receives `0` tasks on `/dashboard` and HTTP `404` when attempting `GET /tasks/<id>/edit`, `POST /tasks/<id>/edit`, `POST /tasks/<id>/toggle`, or `POST /tasks/<id>/delete` on `User A`'s task).
  - CSRF rejection (`400`) when `csrf_token` is omitted on `POST /register`.

### Actual `pytest` Results

Command executed inside `E:\ai\Task 23`:
```cmd
.venv\Scripts\python.exe -m pytest -v
```
Result: **`12 passed in 3.19s`** (`0` failed, `0` skipped).

---

## 5. Remaining Limitations & Manual Steps

1. **Manual browser walkthrough:** Visually test `/register`, `/login`, `/dashboard` (including mobile screen resize and the JavaScript delete confirmation dialog) by running `python app.py`.
2. **Genuine screenshots:** Capture real screenshots after manual browser testing and add them to [`README.md`](README.md).
3. **GitHub & Render deployment:** Initialize Git, push to `task-23-ship-app-with-ai-help`, deploy to Render with a Persistent Disk (`DATABASE_PATH`), and verify the live Render URL (not yet deployed).
