"""Public pages."""
from flask import Blueprint, abort, current_app, render_template, request
from sqlalchemy import func

from extensions import db
from models import CATEGORIES, Announcement, Department

bp = Blueprint("public", __name__)


@bp.get("/")
def home():
    latest = db.session.scalars(
        db.select(Announcement)
        .order_by(Announcement.is_pinned.desc(), Announcement.published_at.desc())
        .limit(3)
    ).all()
    counts = {
        "departments": db.session.scalar(db.select(func.count(Department.id))),
        "announcements": db.session.scalar(db.select(func.count(Announcement.id))),
    }
    return render_template("index.html", latest=latest, counts=counts)


@bp.get("/departments")
def departments():
    items = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    return render_template("departments.html", departments=items)


@bp.get("/announcements")
def announcements():
    category = request.args.get("category", "")
    page = request.args.get("page", 1, type=int)
    query = db.select(Announcement).order_by(
        Announcement.is_pinned.desc(), Announcement.published_at.desc()
    )
    if category:
        if category not in CATEGORIES:
            abort(404)
        query = query.where(Announcement.category == category)
    pagination = db.paginate(
        query, page=page, per_page=current_app.config["ANNOUNCEMENTS_PER_PAGE"], error_out=False
    )
    return render_template(
        "announcements.html", pagination=pagination, categories=CATEGORIES, active_category=category
    )


@bp.get("/announcements/<int:announcement_id>")
def announcement_detail(announcement_id: int):
    item = db.get_or_404(Announcement, announcement_id)
    return render_template("announcement_detail.html", item=item)


@bp.get("/about")
def about():
    return render_template("about.html")
