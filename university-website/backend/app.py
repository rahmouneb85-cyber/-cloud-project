"""Flask application factory."""
from datetime import datetime

from flask import Flask, g, render_template, session
from flask_wtf.csrf import CSRFError
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from config import PROJECT_ROOT, Config, build_database_uri
from extensions import csrf, db

FRONTEND_DIR = PROJECT_ROOT / "frontend"


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(FRONTEND_DIR / "templates"),
        static_folder=str(FRONTEND_DIR / "static"),
    )
    app.config.from_object(Config)
    app.config.update(overrides or {})

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = build_database_uri()
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is not set. Generate one and put it in .env (see .env.example).")
    if app.config["BEHIND_PROXY"]:
        # Render / reverse proxies terminate TLS: trust X-Forwarded-* headers once.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    csrf.init_app(app)

    from routes.admin import bp as admin_bp
    from routes.public import bp as public_bp
    from cli import register_cli

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    register_cli(app)

    register_hooks(app)
    register_errors(app)
    return app


def register_hooks(app: Flask) -> None:
    from models import AdminUser

    @app.before_request
    def load_admin():
        admin_id = session.get("admin_id")
        g.admin = db.session.get(AdminUser, admin_id) if admin_id else None
        if admin_id and g.admin is None:
            session.pop("admin_id", None)  # account deleted: drop stale session

    @app.context_processor
    def inject_globals():
        return {
            "university": app.config["UNIVERSITY"],
            "current_admin": g.get("admin"),
            "now_year": datetime.now().year,
        }

    @app.template_filter("fmt_date")
    def fmt_date(value, pattern="%d %B %Y"):
        return value.strftime(pattern) if value else ""

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'self'",
        )
        if g.get("admin") is not None or "/admin" in (response.headers.get("Location") or ""):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    def health():
        """Liveness + database connectivity check (used by Docker and Render)."""
        try:
            db.session.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001
            return {"status": "error", "database": "unreachable"}, 503
        return {"status": "ok", "database": "connected"}


def register_errors(app: Flask) -> None:
    def page(code, title, message):
        return render_template("error.html", code=code, title=title, message=message), code

    @app.errorhandler(CSRFError)
    def csrf_error(_e):
        return page(400, "Session expired", "Your form session expired or was invalid. Please go back, reload the page and try again.")

    @app.errorhandler(400)
    def bad_request(_e):
        return page(400, "Bad request", "The request could not be understood.")

    @app.errorhandler(404)
    def not_found(_e):
        return page(404, "Page not found", "The page you are looking for does not exist or has been moved.")

    @app.errorhandler(413)
    def too_large(_e):
        return page(413, "Request too large", "The submitted data is too large.")

    @app.errorhandler(500)
    def server_error(_e):
        db.session.rollback()
        return page(500, "Something went wrong", "An unexpected error occurred. Please try again later.")
