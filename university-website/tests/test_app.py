"""End-to-end tests against a real PostgreSQL database (see README > Testing)."""
import pytest
from conftest import ADMIN_PASS, ADMIN_USER, csrf_from

pytestmark = pytest.mark.usefixtures("app")


def _form_token(client, url):
    return csrf_from(client.get(url).data)


def _new_announcement(client, **overrides):
    data = {"title": "Test announcement", "content": "This is the body of the test announcement.",
            "category": "Events", "department_id": "", "csrf_token": _form_token(client, "/admin/announcements/new")}
    data.update(overrides)
    return client.post("/admin/announcements/new", data=data)


# ------------------------------------------------------------ public pages
@pytest.mark.parametrize("url", ["/", "/departments", "/announcements", "/about", "/announcements/1", "/admin/login"])
def test_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_health_checks_database(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json == {"status": "ok", "database": "connected"}


def test_departments_come_from_database(client):
    html = client.get("/departments").get_data(as_text=True)
    assert "Computer Science" in html and "Life Sciences" in html


def test_announcements_come_from_database_and_filter(client):
    assert "Spring semester registration" in client.get("/announcements").get_data(as_text=True)
    exams = client.get("/announcements?category=Exams").get_data(as_text=True)
    assert "Mid-term examination timetable" in exams and "Annual Career Fair" not in exams
    assert client.get("/announcements?category=Nope").status_code == 404


def test_pagination(client):
    assert "Page 1 of 2" in client.get("/announcements").get_data(as_text=True)
    assert client.get("/announcements?page=2").status_code == 200


def test_unknown_page_404(client):
    assert client.get("/does-not-exist").status_code == 404
    assert client.get("/announcements/99999").status_code == 404


# ----------------------------------------------------- unauthorised access
ADMIN_GETS = ["/admin/", "/admin/announcements/new", "/admin/announcements/1/edit"]
ADMIN_POSTS = ["/admin/announcements/new", "/admin/announcements/1/edit",
               "/admin/announcements/1/delete", "/admin/logout"]


@pytest.mark.parametrize("url", ADMIN_GETS)
def test_admin_get_requires_login(client, url):
    r = client.get(url)
    assert r.status_code == 302 and "/admin/login" in r.headers["Location"]


@pytest.mark.parametrize("url", ADMIN_POSTS)
def test_admin_post_requires_login(client, url, app):
    # CSRF is validated first, so test auth with CSRF satisfied via a public form token.
    token = csrf_from(client.get("/admin/login").data)
    r = client.post(url, data={"csrf_token": token})
    assert r.status_code == 302 and "/admin/login" in r.headers["Location"]
    from extensions import db
    from models import Announcement
    with app.app_context():
        assert db.session.get(Announcement, 1) is not None  # nothing deleted


# --------------------------------------------------------------- auth
def test_login_wrong_password(client, login):
    r = login(password="wrong-password")
    assert r.status_code == 401
    assert client.get("/admin/").status_code == 302


def test_login_unknown_user(login):
    assert login(username="ghost").status_code == 401


def test_login_without_csrf_rejected(client):
    r = client.post("/admin/login", data={"username": ADMIN_USER, "password": ADMIN_PASS})
    assert r.status_code == 400


def test_login_success_and_logout(client, login):
    r = login()
    assert r.status_code == 302 and r.headers["Location"].endswith("/admin/")
    assert client.get("/admin/").status_code == 200
    token = _form_token(client, "/admin/")
    assert client.post("/admin/logout", data={"csrf_token": token}).status_code == 302
    assert client.get("/admin/").status_code == 302  # session destroyed


def test_logout_requires_post(client, login):
    login()
    assert client.get("/admin/logout").status_code == 405


def test_open_redirect_blocked(client):
    token = csrf_from(client.get("/admin/login").data)
    r = client.post("/admin/login?next=https://evil.example/", data={
        "username": ADMIN_USER, "password": ADMIN_PASS, "csrf_token": token})
    assert r.headers["Location"].endswith("/admin/")


def test_password_is_hashed(app):
    from extensions import db
    from models import AdminUser
    with app.app_context():
        u = db.session.scalar(db.select(AdminUser))
        assert u.password_hash != ADMIN_PASS and u.password_hash.split("$")[0] in {"scrypt", "pbkdf2:sha256"} or ":" in u.password_hash


def test_bruteforce_throttle(client, login):
    for _ in range(5):
        assert login(password="bad-guess").status_code == 401
    assert login().status_code == 429  # even the right password is blocked


# --------------------------------------------------------------- CRUD
def test_create_announcement(client, login):
    login()
    r = _new_announcement(client, title="Brand new notice", department_id="1", is_pinned="on")
    assert r.status_code == 302
    assert "Brand new notice" in client.get("/announcements").get_data(as_text=True)


def test_create_validation_errors(client, login):
    login()
    r = _new_announcement(client, title="ab", content="short", category="Bogus", department_id="9999")
    html = r.get_data(as_text=True)
    assert r.status_code == 422
    for msg in ("Title must be", "Content must be", "valid category", "valid department"):
        assert msg in html


def test_create_requires_csrf(client, login):
    login()
    r = client.post("/admin/announcements/new", data={"title": "No token here", "content": "x" * 20, "category": "Events"})
    assert r.status_code == 400


def test_edit_announcement(client, login):
    login()
    token = _form_token(client, "/admin/announcements/1/edit")
    r = client.post("/admin/announcements/1/edit", data={
        "title": "Edited title", "content": "Edited content that is long enough.", "category": "Research",
        "department_id": "", "csrf_token": token})
    assert r.status_code == 302
    html = client.get("/announcements/1").get_data(as_text=True)
    assert "Edited title" in html and "Edited content" in html


def test_edit_form_prefilled(client, login, app):
    from extensions import db
    from models import Announcement
    with app.app_context():
        title = db.session.get(Announcement, 1).title
    login()
    assert title in client.get("/admin/announcements/1/edit").get_data(as_text=True)


def test_edit_missing_returns_404(client, login):
    login()
    assert client.get("/admin/announcements/99999/edit").status_code == 404


def test_delete_announcement(client, login):
    login()
    token = _form_token(client, "/admin/")
    assert client.post("/admin/announcements/1/delete", data={"csrf_token": token}).status_code == 302
    assert client.get("/announcements/1").status_code == 404
    assert client.post("/admin/announcements/1/delete", data={"csrf_token": token}).status_code == 404


def test_delete_via_get_not_allowed(client, login):
    login()
    assert client.get("/admin/announcements/1/delete").status_code == 405


# ------------------------------------------------------------ security
def test_xss_is_escaped(client, login):
    login()
    _new_announcement(client, title="<script>alert(1)</script>")
    html = client.get("/announcements").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_sql_injection_stored_literally(client, login):
    login()
    payload = "x'); DROP TABLE announcements;--"
    assert _new_announcement(client, title=payload).status_code == 302
    assert payload in client.get("/announcements").get_data(as_text=True).replace("&#39;", "'")
    assert client.get("/announcements").status_code == 200  # table still exists


def test_security_headers_and_cookie_flags(client, login):
    r = client.get("/")
    assert r.headers["X-Frame-Options"] == "DENY" and "default-src 'self'" in r.headers["Content-Security-Policy"]
    r = login()
    cookie = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
