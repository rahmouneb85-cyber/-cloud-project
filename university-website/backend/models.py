"""SQLAlchemy models. They mirror database/schema.sql, the single source of truth."""
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db

CATEGORIES = ("Academic", "Exams", "Events", "Administration", "Student Life", "Research")


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=False)
    head = db.Column(db.String(120))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    announcements = db.relationship("Announcement", back_populates="department")


class AdminUser(db.Model):
    __tablename__ = "admin_users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())
    last_login_at = db.Column(db.DateTime(timezone=True))

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)  # salted PBKDF2/scrypt

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Announcement(db.Model):
    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default="Academic")
    is_pinned = db.Column(db.Boolean, nullable=False, default=False)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"))
    author_id = db.Column(db.Integer, db.ForeignKey("admin_users.id", ondelete="SET NULL"))
    published_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    department = db.relationship("Department", back_populates="announcements")
    author = db.relationship("AdminUser")

    @property
    def excerpt(self) -> str:
        text = " ".join(self.content.split())
        return text if len(text) <= 180 else text[:177].rstrip() + "..."
