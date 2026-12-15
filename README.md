A secure full-stack Student Task Manager web application built with Python, Flask, SQLite, Werkzeug password hashing, and Flask-WTF CSRF protection for managing personal study tasks.

# Student Task Manager (Task 23 – Ship an App with AI Help)

## 1. Project Overview

**Student Task Manager** is a multi-user Flask web application where students can register an account, log in securely, and manage their own personal tasks privately. Every task query and action enforces strict user ownership checks (`WHERE id = ? AND user_id = ?`), parameterized SQLite queries, and CSRF token validation.

---

## 2. Application Features

### Authentication & Security
- Student registration with server-side validation for username (`2`–`50` chars), email format, and password length (`8`–`128` chars) plus password confirmation.
- Duplicate email prevention (case-insensitive normalization + database `UNIQUE` constraint).
- Password hashing using **Werkzeug** (`generate_password_hash` / `check_password_hash`)—plain-text passwords are never stored or returned.
- Secure Flask session login/logout (`session.clear()` on login/logout, `HttpOnly`, `SameSite=Lax`, configurable `SESSION_COOKIE_SECURE`).
- **Flask-WTF** `CSRFProtect` enabled on every `POST` form (`register`, `login`, `logout`, `add`, `edit`, `toggle`, `delete`).
- Environment-based configuration for `SECRET_KEY` and `DATABASE_PATH` (see [`.env.example`](.env.example)).

### Student Task Management
- Protected dashboard (`@login_required` verified against SQLite user records).
- Add tasks with title (`1`–`120` chars) and optional description (`<= 1000` chars).
- View all tasks with live summary counters (`Total`, `Pending`, `Completed`), timestamps, and responsive cards.
- Edit task title, description, and status (`pending` / `completed`).
- Mark tasks completed or reopen as pending.
- Delete tasks with a JavaScript confirmation dialog.
- Search tasks by title (`LIKE` wildcards `%` and `_` safely escaped) and filter by status (`All`, `Pending`, `Completed`).
- Strict task ownership isolation: users can never view, edit, toggle, or delete another user's tasks.

---

## 3. Technology Stack

- **Backend:** Python `3.13.1`, Flask (`3.1.3`), Flask-WTF (`1.3.0`), Werkzeug (`3.1.9`)
- **Database:** SQLite (`sqlite3` with `PRAGMA foreign_keys = ON`)
- **Frontend:** HTML5 (Jinja2 templates), CSS3 (`static/style.css`), JavaScript (`static/script.js`)
- **Testing:** `pytest` (`9.2.0`) + Flask test client
- **Production Server / Hosting Prep:** `gunicorn` (`27.0.1`) + [`Procfile`](Procfile) for Render

---

## 4. Project Structure

```text
Task 23/
├── app.py                  # Flask application factory, routes, CSRF, and error handlers
├── auth.py                 # Registration, authentication, password hashing, @login_required
├── database.py             # Configurable SQLite connection & schema initialization
├── models.py               # Parameterized task CRUD, search/filter, and ownership checks
├── requirements.txt        # Production & test Python dependencies
├── Procfile                # Gunicorn startup command for Render
├── .env.example            # Template for environment variables
├── .gitignore              # Excludes .venv/, instance/, *.db, .env, caches
├── README.md               # Setup, usage, deployment, and project documentation
├── AI_USAGE_LOG.md         # Honest record of AI usage, reviews, and test results
├── templates/
│   ├── base.html           # Shared responsive layout, navigation, and live flash messages
│   ├── login.html          # Student login page
│   ├── register.html       # Student registration page
│   └── dashboard.html      # Protected task management dashboard
├── static/
│   ├── style.css           # Responsive accessible styles and :focus-visible rings
│   └── script.js           # Delete confirmation prompt
└── tests/
    ├── conftest.py         # Temporary SQLite DB fixture and CSRF test helpers
    ├── test_auth.py        # Authentication, CSRF, DB init, and error handling tests
    └── test_tasks.py       # CRUD, search/filter, validation, and user isolation tests
```

---

## 5. Installation Instructions & Windows CMD Setup

### 5–8. Virtual Environment & Dependency Installation (Windows CMD)

1. Open Windows Command Prompt (`cmd.exe`) inside `E:\ai\Task 23`:
   ```cmd
   cd /d "E:\ai\Task 23"
   python --version
   ```
2. Create a Python virtual environment:
   ```cmd
   python -m venv .venv
   ```
3. Activate the virtual environment in Windows CMD:
   ```cmd
   .venv\Scripts\activate.bat
   ```
4. Install dependencies from [`requirements.txt`](requirements.txt):
   ```cmd
   pip install -r requirements.txt
   ```

### 9. Environment Variable Setup

Create a local `.env` file (or set variables in CMD) based on [`.env.example`](.env.example):

```cmd
copy .env.example .env
```

Generate a random local `SECRET_KEY`:

```cmd
python -c "import secrets; print(secrets.token_hex(32))"
```

In Windows CMD (current session), you can also set variables directly:

```cmd
set SECRET_KEY=paste-your-generated-hex-key-here
set DATABASE_PATH=instance\student_tasks.db
set FLASK_DEBUG=false
set SESSION_COOKIE_SECURE=false
```

*(Note: Never commit `.env` or real secret keys to GitHub. When running locally without `RENDER` set, `app.py` uses an ephemeral `secrets.token_hex(32)` key per run if `SECRET_KEY` is not set; in production with `RENDER=true`, `SECRET_KEY` is strictly required.)*

---

## 10. How to Run the Application (Windows CMD)

With `.venv` activated inside `E:\ai\Task 23`:

```cmd
python app.py
```

Open `http://127.0.0.1:5000` in your browser, register a student account on `/register`, log in on `/login`, and manage your tasks on `/dashboard`.

---

## 11. How to Run Automated Tests (Windows CMD)

Run the full `pytest` suite (`tests/test_auth.py` and `tests/test_tasks.py`):

```cmd
cd /d "E:\ai\Task 23"
.venv\Scripts\python.exe -m pytest -v
```

Syntax-check all Python files:

```cmd
.venv\Scripts\python.exe -m py_compile app.py auth.py database.py models.py tests/conftest.py tests/test_auth.py tests/test_tasks.py
```

Verified result: **`12 passed in 3.19s`** (`0` failed) using isolated temporary SQLite databases and real Flask-WTF CSRF tokens.

---

## 12. Database Explanation

[`database.py`](database.py) automatically creates the SQLite database file at `DATABASE_PATH` (default: `instance/student_tasks.db`) with `PRAGMA foreign_keys = ON` and two normalized tables:

1. **`users`**
   - `id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `username` (`TEXT NOT NULL`)
   - `email` (`TEXT NOT NULL UNIQUE`)
   - `password_hash` (`TEXT NOT NULL`)
   - `created_at` (`TEXT NOT NULL DEFAULT (datetime('now'))`)
2. **`tasks`**
   - `id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `user_id` (`INTEGER NOT NULL`, `FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE`)
   - `title` (`TEXT NOT NULL`)
   - `description` (`TEXT NOT NULL DEFAULT ''`)
   - `status` (`TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed'))`)
   - `created_at` (`TEXT NOT NULL DEFAULT (datetime('now'))`)
   - `updated_at` (`TEXT NOT NULL DEFAULT (datetime('now'))`)

---

## 13. Deployment Instructions (Render)

> [!IMPORTANT]
> **SQLite Persistence Warning on Render:** Render's default container filesystem is **ephemeral**—any SQLite database saved inside the container directory is wiped on redeploys, restarts, or spins. To persist user and task data on Render, attach a **Render Persistent Disk** (for example mounted at `/var/data`) and point `DATABASE_PATH=/var/data/student_tasks.db` (or migrate to PostgreSQL for multi-instance deployments).

> **Deployment status:** Ready for deployment configuration; **not yet deployed or verified against a live Render URL** (no live URL is claimed here).

Steps to deploy on **Render** from your GitHub repository (`task-23-ship-app-with-ai-help`):

1. Push your project to a public GitHub repository named `task-23-ship-app-with-ai-help`.
2. In Render, create a new **Web Service** connected to that repository.
3. Configure:
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app` (matches [`Procfile`](Procfile))
4. *(Recommended for SQLite persistence)* Attach a **Disk** mounted at `/var/data`.
5. Set **Environment Variables** in Render's dashboard:
   - `SECRET_KEY`: generate a long random secret value
   - `DATABASE_PATH`: `/var/data/student_tasks.db`
   - `FLASK_DEBUG`: `false`
   - `SESSION_COOKIE_SECURE`: `true` (enforces HTTPS session cookies)
   - `RENDER`: `true`
6. After Render builds and starts the service, open the live Render URL and test registration, login, and task persistence across reloads before sharing the link.

---

## 14. Screenshots

### 1. Student Login Page (`/login`)

![Student Login Page](screenshots/01-login-page.png)

Initial Student Login view at `http://127.0.0.1:5000/login`.

### 2. Student Registration Page (`/register`)

![Create Student Account Page](screenshots/02-register-page.png)

Registration form at `http://127.0.0.1:5000/register` with accessible labels and password confirmation.

### 3. Filling Out Registration Form

![Registration Form Filled](screenshots/03-register-filled.png)

Completed registration fields (`Gowsick`, `24ai032@nandhaengg.org`, masked passwords) with visible focus ring.

### 4. Registration Success Redirect

![Registration Success Confirmation](screenshots/04-register-success.png)

Redirected to `/login` displaying `"Registration successful! Please log in."`.

### 5. Signing In with Registered Account

![Login Form Filled](screenshots/05-login-filled.png)

Entering registered email (`24ai032@nandhaengg.org`) and masked password on `/login`.

### 6. Protected Student Dashboard (`/dashboard` – Empty State)

![Empty Student Dashboard](screenshots/06-dashboard-empty.png)

Authenticated dashboard showing `"Signed in as Gowsick"`, `"Welcome back, Gowsick!"`, empty state message, and zero task counts (`Total: 0`, `Pending: 0`, `Completed: 0`).

### 7. Task Creation & Completion Tracking (`All Statuses`)

![Dashboard with Pending and Completed Tasks](screenshots/07-dashboard-tasks.png)

Dashboard displaying two tasks (`task` marked `Pending` and `task 2` marked `Completed` with strikethrough styling) and updated counters (`Total: 2`, `Pending: 1`, `Completed: 1`).

### 8. Filtering Pending Tasks (`?status=pending`)

![Dashboard Filtered by Pending Status](screenshots/08-filter-pending.png)

Task list filtered to show only `Pending` tasks.

### 9. Filtering Completed Tasks (`?status=completed`)

![Dashboard Filtered by Completed Status](screenshots/09-filter-completed.png)

Task list filtered to show only `Completed` tasks.

### 10. Logging Out Safely (`POST /logout`)

![Logout Confirmation on Login Page](screenshots/10-logout-confirmation.png)

Session cleared after clicking **Log Out**, returning to `/login` with `"You have been logged out."`.

---

## 15. What I Learned

- Enforcing **task ownership in every SQL query** (`WHERE id = ? AND user_id = ?`) prevents cross-user data leaks even if someone guesses a task ID URL like `/tasks/1/edit` or `/tasks/1/delete`.
- Keeping **`SECRET_KEY` out of source code** (with a strict production check when `RENDER` is set) and enabling **Flask-WTF CSRF tokens** on every `POST` form (`logout` included!) closes major web security gaps.
- Always test with **CSRF enabled** in `pytest` rather than turning CSRF off globally, so broken forms without tokens are caught automatically.
- SQLite works cleanly out of the box locally and in tests, while cloud platforms like Render require an explicit persistent disk (`DATABASE_PATH`) so data survives restarts.
