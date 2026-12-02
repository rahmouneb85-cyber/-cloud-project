"""Admin section: login, dashboard, announcement CRUD. Every route except
login is protected by @login_required."""
import time
from collections import defaultdict, deque
from functools import wraps
from urllib.parse import urlparse

from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, session, url_for)
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import CATEGORIES, AdminUser, Announcement, Department

bp = Blueprint("admin", __name__)

# Hash compared when the username does not exist, so response time does not
# reveal whether an account exists.
_DUMMY_HASH = generate_password_hash("not-a-real-password")

# Simple brute-force throttle (per worker process): 5 failures / 5 minutes / IP.
_FAILED: dict[str, deque] = defaultdict(deque)
_MAX_FAILS, _WINDOW = 5, 300


def _throttled(key: str) -> bool:
    now, q = time.time(), _FAILED[key]
    while q and now - q[0] > _WINDOW:
        q.popleft()
    return len(q) >= _MAX_FAILS


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("admin") is None:
            flash("Please sign in to access the administration area.", "warning")
            return redirect(url_for("admin.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def _safe_next(target: str | None) -> str | None:
    """Only allow same-site relative redirects (prevents open redirects)."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    parsed = urlparse(target)
    return target if not parsed.netloc and not parsed.scheme else None


# ----------------------------------------------------------------- auth
@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("admin") is not None:
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()[:50]
        password = request.form.get("password", "")[:200]
        ip = request.remote_addr or "unknown"

        if _throttled(ip):
            flash("Too many failed attempts. Please wait a few minutes and try again.", "error")
            return render_template("admin/login.html", username=username), 429

        user = db.session.scalar(db.select(AdminUser).where(AdminUser.username == username))
        if user:
            valid = user.check_password(password)
        else:
            check_password_hash(_DUMMY_HASH, password)  # equalise timing
            valid = False

        if valid:
            _FAILED.pop(ip, None)
            session.clear()  # new session on login (prevents session fixation)
            session["admin_id"] = user.id
            session.permanent = True
            user.last_login_at = func.now()
            db.session.commit()
            flash(f"Welcome back, {user.username}.", "success")
            return redirect(_safe_next(request.args.get("next")) or url_for("admin.dashboard"))

        _FAILED[ip].append(time.time())
        flash("Invalid username or password.", "error")  # deliberately generic
        return render_template("admin/login.html", username=username), 401

    return render_template("admin/login.html", username="")


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin.login"))


# ------------------------------------------------------------ dashboard
@bp.get("/")
@login_required
def dashboard():
    page = request.args.get("page", 1, type=int)
    pagination = db.paginate(
        db.select(Announcement).order_by(Announcement.published_at.desc()),
        page=page, per_page=current_app.config["ADMIN_PER_PAGE"], error_out=False,
    )
    totals = {
        "announcements": db.session.scalar(db.select(func.count(Announcement.id))),
        "pinned": db.session.scalar(db.select(func.count(Announcement.id)).where(Announcement.is_pinned)),
        "departments": db.session.scalar(db.select(func.count(Department.id))),
    }
    return render_template("admin/dashboard.html", pagination=pagination, totals=totals)


# ------------------------------------------------------------------ CRUD
def _departments():
    return db.session.scalars(db.select(Department).order_by(Department.name)).all()


def _validate(form) -> tuple[dict, dict]:
    """Return (clean_values, errors) for the announcement form."""
    title = form.get("title", "").strip()
    content = form.get("content", "").strip()
    category = form.get("category", "")
    dept_raw = form.get("department_id", "")
    errors: dict[str, str] = {}

    if not 3 <= len(title) <= 200:
        errors["title"] = "Title must be between 3 and 200 characters."
    if not 10 <= len(content) <= 5000:
        errors["content"] = "Content must be between 10 and 5000 characters."
    if category not in CATEGORIES:
        errors["category"] = "Please choose a valid category."

    department_id = None
    if dept_raw:
        if dept_raw.isdigit() and db.session.get(Department, int(dept_raw)):
            department_id = int(dept_raw)
        else:
            errors["department_id"] = "Please choose a valid department."

    clean = {
        "title": title, "content": content, "category": category,
        "department_id": department_id, "is_pinned": form.get("is_pinned") == "on",
    }
    return clean, errors


def _render_form(item, values, errors, status=200):
    return render_template(
        "admin/announcement_form.html", item=item, values=values, errors=errors,
        categories=CATEGORIES, departments=_departments(),
    ), status


@bp.route("/announcements/new", methods=["GET", "POST"])
@login_required
def create_announcement():
    if request.method == "POST":
        clean, errors = _validate(request.form)
        if errors:
            return _render_form(None, {**clean, "department_id": request.form.get("department_id", "")}, errors, 422)
        item = Announcement(**clean, author_id=g.admin.id)
        db.session.add(item)
        db.session.commit()
        flash("Announcement published.", "success")
        return redirect(url_for("admin.dashboard"))
    return _render_form(None, {"category": CATEGORIES[0], "is_pinned": False}, {})


@bp.route("/announcements/<int:announcement_id>/edit", methods=["GET", "POST"])
@login_required
def edit_announcement(announcement_id: int):
    item = db.get_or_404(Announcement, announcement_id)
    if request.method == "POST":
        clean, errors = _validate(request.form)
        if errors:
            return _render_form(item, {**clean, "department_id": request.form.get("department_id", "")}, errors, 422)
        for key, value in clean.items():
            setattr(item, key, value)
        db.session.commit()
        flash("Announcement updated.", "success")
        return redirect(url_for("admin.dashboard"))
    values = {
        "title": item.title, "content": item.content, "category": item.category,
        "department_id": item.department_id, "is_pinned": item.is_pinned,
    }
    return _render_form(item, values, {})


@bp.post("/announcements/<int:announcement_id>/delete")
@login_required
def delete_announcement(announcement_id: int):
    item = db.session.get(Announcement, announcement_id)
    if item is None:
        abort(404)
    db.session.delete(item)
    db.session.commit()
    flash("Announcement deleted.", "success")
    return redirect(url_for("admin.dashboard"))
