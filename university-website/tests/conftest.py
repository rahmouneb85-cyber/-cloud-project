import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

TEST_DB = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")

ADMIN_USER, ADMIN_PASS = "tester", "correct-horse-battery"


@pytest.fixture()
def app():
    if not TEST_DB:
        pytest.skip("TEST_DATABASE_URL not set (point it at an EMPTY test database)")
    from app import create_app
    from extensions import db
    from models import AdminUser

    app = create_app({
        "TESTING": True, "SECRET_KEY": "test-secret", "SQLALCHEMY_DATABASE_URI": TEST_DB,
    })
    from routes import admin as admin_routes
    admin_routes._FAILED.clear()  # isolate the brute-force throttle between tests
    with app.app_context():
        conn = db.session.connection()
        conn.exec_driver_sql("DROP TABLE IF EXISTS announcements, admin_users, departments CASCADE")
        db.session.commit()
        runner = app.test_cli_runner()
        assert runner.invoke(args=["init-db"]).exit_code == 0
        user = AdminUser(username=ADMIN_USER)
        user.set_password(ADMIN_PASS)
        db.session.add(user)
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_from(html: bytes) -> str:
    match = re.search(rb'name="csrf_token" value="([^"]+)"', html)
    assert match, "CSRF token not found in page"
    return match.group(1).decode()


@pytest.fixture()
def login(client):
    def _login(username=ADMIN_USER, password=ADMIN_PASS, follow=False):
        token = csrf_from(client.get("/admin/login").data)
        return client.post(
            "/admin/login", data={"username": username, "password": password, "csrf_token": token},
            follow_redirects=follow,
        )
    return _login
