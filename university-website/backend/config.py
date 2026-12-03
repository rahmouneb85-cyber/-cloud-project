"""Application configuration. Every secret comes from environment variables."""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Loads <project>/.env for local development. In Docker / Render the real
# environment variables are already set and take precedence (override=False).
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def build_database_uri() -> str:
    """DATABASE_URL (Render style) wins; otherwise build it from POSTGRES_* vars."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        # Render / Heroku may give "postgres://"; SQLAlchemy needs "postgresql://".
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url

    required = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_HOST", "POSTGRES_DB")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(
            "Database is not configured. Set DATABASE_URL or all of: "
            + ", ".join(required)
            + f" (missing: {', '.join(missing)}). See .env.example."
        )
    return URL.create(  # URL.create escapes special characters in the password
        "postgresql+psycopg2",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ["POSTGRES_HOST"],
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ["POSTGRES_DB"],
    ).render_as_string(hide_password=False)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = None  # filled in by create_app()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Secure session cookies. SESSION_COOKIE_SECURE must be true behind HTTPS
    # (Render) and false when serving plain HTTP (local / VirtualBox VM).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=int(os.environ.get("SESSION_MINUTES", "60")))

    WTF_CSRF_TIME_LIMIT = 3600
    MAX_CONTENT_LENGTH = 64 * 1024  # forms only: reject large bodies
    ANNOUNCEMENTS_PER_PAGE = 6
    ADMIN_PER_PAGE = 12
    BEHIND_PROXY = _env_bool("BEHIND_PROXY", False)

    SCHEMA_FILE = PROJECT_ROOT / "database" / "schema.sql"
    SEED_FILE = PROJECT_ROOT / "database" / "seed.sql"

    # Public information about the (fictional) university.
    UNIVERSITY = {
        "name": "Northbridge University",
        "tagline": "Knowledge with purpose. Research with impact.",
        "founded": 1962,
        "stats": {"students": "18,400", "faculty": "1,250", "programmes": "96", "countries": "74"},
    }
