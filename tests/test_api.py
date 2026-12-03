"""Defensive integration tests using isolated SQLite files."""

import hashlib
import sqlite3
import time

import pytest

from spamistan import create_app
from spamistan.storage import db

PASSWORD = "example passphrase for tests"


@pytest.fixture()
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "chat.db")})


def post(client, url, data=None):
    token = client.get("/api/csrf").json["csrf_token"]
    return client.post(url, json=data, headers={"X-CSRF-Token": token})


def signup(client, name="alice"):
    response = post(
        client,
        "/api/register",
        {"username": name, "full_name": name.title(), "password": PASSWORD},
    )
    assert response.status_code == 201, response.json
    return response.json["user_id"]


def test_session_lifecycle_and_logout_revokes_copy(app):
    client = app.test_client()
    user_id = signup(client)
    assert client.get("/api/check-auth").json["user"]["id"] == user_id
    with app.app_context():
        assert db().execute("SELECT password_hash FROM users").fetchone()[0].startswith("scrypt:")
    cookie = client.get_cookie("session").value
    assert post(client, "/api/logout").status_code == 200
    copied = app.test_client()
    copied.set_cookie("session", cookie)
    assert copied.get("/api/check-auth").status_code == 401
    assert (
        post(client, "/api/login", {"username": "alice", "password": PASSWORD}).status_code == 200
    )


def test_legacy_password_upgrades(app):
    with app.app_context(), db() as conn:
        conn.execute(
            "INSERT INTO users (username, full_name, password_hash) VALUES (?, ?, ?)",
            ("old.user", "Old User", hashlib.sha256(b"oldpass").hexdigest()),
        )
    client = app.test_client()
    assert (
        post(client, "/api/login", {"username": "old.user", "password": "oldpass"}).status_code
        == 200
    )
    with app.app_context():
        assert db().execute("SELECT password_hash FROM users").fetchone()[0].startswith("scrypt:")


def test_session_expires_server_side(app):
    client = app.test_client()
    signup(client)
    with app.app_context(), db() as conn:
        conn.execute("UPDATE login_sessions SET expires_at = ?", (int(time.time()) - 1,))
    assert client.get("/api/check-auth").status_code == 401


@pytest.mark.parametrize(
    "path", ["/api/messages", "/api/users", "/api/private-messages/1", "/api/conversations"]
)
def test_chat_reads_require_authentication(app, path):
    assert app.test_client().get(path).status_code == 401


def test_private_messages_stay_with_participants(app):
    alice, bob, outsider = (app.test_client() for _ in range(3))
    alice_id = signup(alice)
    bob_id = signup(bob, "bob")
    signup(outsider, "chris")
    response = post(
        alice, f"/api/private-messages/{bob_id}", {"content": "hello", "sender_id": bob_id}
    )
    assert response.status_code == 201
    assert bob.get(f"/api/private-messages/{alice_id}").json["messages"][0]["sender_id"] == alice_id
    assert outsider.get(f"/api/private-messages/{alice_id}").json["messages"] == []
    assert bob.get("/api/messages").json["messages"] == []
    assert bob.get("/api/conversations").json["conversations"][0]["user_id"] == alice_id
    assert post(alice, "/api/private-messages/900", {"content": "hello"}).status_code == 404


def test_csrf_and_request_shape(app):
    client = app.test_client()
    signup(client)
    assert client.post("/api/messages", json={"content": "hello"}).status_code == 403
    assert client.post("/api/logout", headers={"X-CSRF-Token": "wrong"}).status_code == 403
    token = client.get("/api/csrf").json["csrf_token"]
    headers = {"X-CSRF-Token": token}
    assert client.post("/api/messages", data="hello", headers=headers).status_code == 415
    assert client.post("/api/messages", json=[], headers=headers).status_code == 400
    assert client.post("/api/messages", json={"content": 1}, headers=headers).status_code == 400
    assert (
        client.post("/api/messages", json={"content": "a" * 2001}, headers=headers).status_code
        == 400
    )
    assert (
        client.post("/api/messages", json={"content": "a" * 33000}, headers=headers).status_code
        == 413
    )


def test_markup_and_sql_metacharacters_are_data(app):
    client = app.test_client()
    signup(client)
    value = "<em>hello</em> O'Connor"
    assert post(client, "/api/messages", {"content": value}).status_code == 201
    assert client.get("/api/messages").json["messages"][0]["content"] == value
    script = client.get("/chat-script.js").get_data(as_text=True)
    assert "textContent = message.content" in script
    assert "onclick=" not in script


def test_rate_limits(app):
    client = app.test_client()
    token = client.get("/api/csrf").json["csrf_token"]
    headers = {"X-CSRF-Token": token}
    for _ in range(8):
        assert client.post("/api/login", json={}, headers=headers).status_code == 400
    assert client.post("/api/login", json={}, headers=headers).status_code == 429
    signup(client)
    token = client.get("/api/csrf").json["csrf_token"]
    headers = {"X-CSRF-Token": token}
    for _ in range(30):
        assert (
            client.post("/api/messages", json={"content": "hello"}, headers=headers).status_code
            == 201
        )
    assert (
        client.post(
            "/api/private-messages/1", json={"content": "hello"}, headers=headers
        ).status_code
        == 429
    )


def test_paginated_history(app):
    client = app.test_client()
    signup(client)
    for index in range(5):
        assert post(client, "/api/messages", {"content": str(index)}).status_code == 201
    page = client.get("/api/messages?limit=2").json
    assert page["has_more"]
    assert [row["id"] for row in page["messages"]] == [4, 5]
    older = client.get("/api/messages?before=4&limit=2").json
    assert [row["id"] for row in older["messages"]] == [2, 3]
    delta = client.get("/api/messages?since=4").json
    assert [row["id"] for row in delta["messages"]] == [5]
    assert client.get("/api/messages?before=4&since=1").status_code == 400
    assert client.get("/api/messages?limit=101").status_code == 400
    assert client.get("/api/messages?since=-1").status_code == 400


def test_headers_and_safe_errors(app, monkeypatch):
    client = app.test_client()
    assert client.get("/").location == "/login.html"
    assert client.get("/chat.html").status_code == 302
    assert client.get("/app.py").status_code == 404
    response = client.get("/api/csrf", headers={"Origin": "https://example.invalid"})
    assert "Access-Control-Allow-Origin" not in response.headers
    assert "no-store" == response.headers["Cache-Control"]
    assert "script-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get("/health").json == {"status": "ok"}

    def broken_db():
        raise sqlite3.OperationalError("private diagnostic")

    monkeypatch.setattr("spamistan.db", broken_db)
    assert client.get("/health").json == {"error": "Internal Server Error"}


def test_production_requires_key_and_secure_cookies(tmp_path, monkeypatch):
    monkeypatch.setenv("SPAMISTAN_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()
    app = create_app(
        {
            "SECRET_KEY": "example-test-key-with-at-least-32-characters",
            "DATABASE": str(tmp_path / "production.db"),
        }
    )
    response = app.test_client().get("/api/csrf", base_url="https://localhost")
    cookie = response.headers["Set-Cookie"]
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Strict-Transport-Security" in response.headers


def test_create_user_preserves_session_and_duplicate_is_json(app):
    client = app.test_client()
    user_id = signup(client)
    data = {"username": "new_user", "full_name": "New User", "password": PASSWORD}
    assert post(client, "/api/users", data).status_code == 201
    assert post(client, "/api/users", data).json["error"] == "Username already exists"
    assert client.get("/api/check-auth").json["user"]["id"] == user_id


def test_password_forms_use_post_without_javascript(app):
    from html.parser import HTMLParser

    class Forms(HTMLParser):
        methods: dict[str, str] = {}

        def handle_starttag(self, tag, attributes):
            attrs = dict(attributes)
            if tag == "form" and attrs.get("id"):
                self.methods[attrs["id"]] = attrs.get("method", "get").lower()

    client = app.test_client()
    parser = Forms()
    parser.feed(client.get("/login.html").get_data(as_text=True))
    assert parser.methods == {"login-form": "post", "signup-form": "post"}
    assert client.post("/login.html").status_code == 405
