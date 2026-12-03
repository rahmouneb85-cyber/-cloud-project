"""Block until PostgreSQL accepts connections (used by entrypoint.sh)."""
import sys
import time

from sqlalchemy import create_engine, text

from config import build_database_uri

engine = create_engine(build_database_uri(), pool_pre_ping=True)
for attempt in range(1, 31):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("Database is ready.")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001
        print(f"Waiting for database ({attempt}/30): {exc.__class__.__name__}")
        time.sleep(2)
print("Database did not become ready in time.", file=sys.stderr)
sys.exit(1)
