# Northbridge University - Information & Announcement Website

A fictional university website built for a Cloud Computing project: public pages (home, departments,
announcements, about) and a protected admin area with full CRUD on announcements.

**Stack:** Python 3.12 / Flask, Jinja2, vanilla HTML/CSS/JS, PostgreSQL (SQLAlchemy + psycopg2), Gunicorn, Docker.

## 1. Architecture

```
Browser --HTTP--> Flask (Gunicorn) --SQLAlchemy/psycopg2--> PostgreSQL
                    |-- routes/public.py  public pages
                    |-- routes/admin.py   login + dashboard + CRUD (session auth, CSRF)
                    '-- Jinja2 templates + static files from frontend/
```

* `database/schema.sql` is the single source of truth for tables; `models.py` mirrors it.
* Configuration comes only from environment variables (`.env` locally, real env vars in Docker/Render).
* `GET /health` checks the database connection (used by Docker and Render health checks).

## 2. Folder structure

```
university-website/
├── frontend/
│   ├── templates/          base.html, index.html, departments.html, announcements.html, about.html,
│   │   ├── admin/          login.html, dashboard.html, announcement_form.html
│   │   └── partials/       logo, announcement card, pagination
│   └── static/{css,js,images}/
├── backend/
│   ├── app.py              application factory, security headers, error pages, /health
│   ├── config.py           environment-based configuration
│   ├── models.py           Department, Announcement, AdminUser
│   ├── extensions.py       db + CSRF instances
│   ├── cli.py              `flask init-db`, `flask create-admin`
│   ├── routes/             public.py, admin.py
│   ├── wsgi.py, wait_for_db.py, requirements.txt
├── database/               schema.sql, seed.sql
├── tests/                  pytest suite (runs against a real PostgreSQL database)
├── Dockerfile, docker-compose.yml, entrypoint.sh, render.yaml
├── .env.example, .gitignore, .dockerignore
└── README.md
```

## 3. Prerequisites

* Python 3.10+ (3.12 recommended), VS Code
* PostgreSQL 14+ and pgAdmin 4
* Docker + Docker Compose plugin (only for the Docker part)

## 4. Create the PostgreSQL database with pgAdmin

1. Open pgAdmin and connect to your server.
2. **Login/Group Roles > Create > Login/Group Role**: name `uni_user` (or your choice); *Definition* tab: set a password; *Privileges* tab: **Can login = Yes**.
3. **Databases > Create > Database**: name `university_db`, **Owner = uni_user**.
4. *(Optional, instead of `flask init-db`)* right-click `university_db` > **Query Tool**, open and run `database/schema.sql`, then `database/seed.sql`.
5. For tests, create a second **empty** database `university_test` with the same owner.

## 5. Environment configuration

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"     # paste the result as SECRET_KEY
```

Edit `.env`: `SECRET_KEY`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST=localhost`,
plus `ADMIN_USERNAME` / `ADMIN_PASSWORD` (at least 10 characters). `.env` is git-ignored.

## 6. Python virtual environment and dependencies (VS Code terminal)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

## 7. Run the application

```bash
cd backend
export FLASK_APP=wsgi.py            # Windows PowerShell: $env:FLASK_APP="wsgi.py"
flask init-db                       # creates tables + sample data (safe to re-run)
flask create-admin                  # uses ADMIN_USERNAME / ADMIN_PASSWORD from .env, or prompts
flask run --debug                   # http://127.0.0.1:5000
```

Admin area: `http://127.0.0.1:5000/admin/login`.

## 8. Testing

Automated (37 tests: pages, DB connection, create/edit/delete, login/logout, unauthorized access, CSRF,
validation, XSS, SQL injection, brute-force throttle). The test database is **wiped on every run**,
so use the dedicated empty `university_test` database:

```bash
# from the project root, venv active
export TEST_DATABASE_URL="postgresql+psycopg2://uni_user:YOUR_PASSWORD@localhost:5432/university_test"
python -m pytest -q tests
```

If the password contains special characters, URL-encode them (`#` becomes `%23`).

Manual checklist: `/`, `/departments`, `/announcements`, `/about` load; `/health` returns
`{"database":"connected","status":"ok"}`; visiting `/admin/` logged out redirects to the login page;
log in, add, edit and delete an announcement, then log out.

## 9. Docker deployment (Ubuntu VirtualBox VM)

Services: `web` (Flask + Gunicorn) and `db` (PostgreSQL 16, named volume `pgdata`). The database sits on an
`internal` network only; just `web` is published.

```bash
# on the Ubuntu VM
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER      # log out and back in once
cd university-website
cp .env.example .env && nano .env  # fill SECRET_KEY, POSTGRES_*, ADMIN_*  (POSTGRES_HOST is set by compose)
docker compose up --build -d
docker compose logs -f web         # wait for "Listening at: http://0.0.0.0:8000"
```

Open `http://<VM-IP>:8000`. In VirtualBox use a **Bridged Adapter**, or NAT with a port-forward rule
(host 8000 -> guest 8000). Keep `SESSION_COOKIE_SECURE=false` while serving plain HTTP, otherwise login cookies are dropped.

Useful: `docker compose ps`, `docker compose down` (keeps data), `docker compose down -v` (deletes the database volume).
Data persists across restarts in the `pgdata` volume.

## 10. Render deployment

1. Push the project to GitHub (`.env` is git-ignored).
2. **Blueprint (easiest):** Render dashboard > **New > Blueprint** > pick the repository. `render.yaml` creates the
   PostgreSQL database and the Docker web service and wires `DATABASE_URL` automatically. Enter `ADMIN_USERNAME`
   and `ADMIN_PASSWORD` when asked. Check plan names and free-tier limits in Render's current pricing; edit `plan:` if needed.
3. **Manual alternative:** create a *PostgreSQL* service, then a *Web Service* (Runtime: Docker) in the same region.
   Set env vars: `DATABASE_URL` (the database's **Internal** URL), `SECRET_KEY`, `SESSION_COOKIE_SECURE=true`,
   `BEHIND_PROXY=true`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`. Health check path: `/health`.
4. On start the container creates the tables and the admin account automatically (`entrypoint.sh`).

## Security notes

* Passwords hashed with Werkzeug (scrypt); login responses are generic and timing-equalised; sessions are renewed on login.
* All admin routes use `@login_required`; logout and delete are POST-only; CSRF tokens on every form (Flask-WTF).
* SQLAlchemy parameterised queries; Jinja2 auto-escaping; strict Content-Security-Policy and other security headers.
* Cookies: `HttpOnly`, `SameSite=Lax`, `Secure` when `SESSION_COOKIE_SECURE=true`.
* The login throttle (5 failures / 5 min / IP) is kept in memory per Gunicorn worker. It is a basic protection, not a distributed rate limiter.
