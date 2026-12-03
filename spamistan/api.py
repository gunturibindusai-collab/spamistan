"""Authentication, account and chat API routes."""

import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from functools import wraps

from flask import Blueprint, abort, current_app, g, jsonify, request, session
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import check_password_hash, generate_password_hash

from .storage import db

api = Blueprint("api", __name__, url_prefix="/api")
limiter = Limiter(get_remote_address)
USERNAME = re.compile(r"[A-Za-z0-9_]{3,32}")
MAX_MESSAGE = 2000
MAX_SQLITE_ID = 2**63 - 1
DUMMY_HASH = generate_password_hash(secrets.token_hex(32))


def digest(value: str) -> str:
    """Hash a random session token for storage."""
    return hashlib.sha256(value.encode()).hexdigest()


def current_user() -> sqlite3.Row | None:
    """Resolve a live session once per request."""
    if "user" not in g:
        token = session.get("sid")
        g.user = (
            db()
            .execute(
                """SELECT users.id, username, full_name FROM login_sessions
                   JOIN users ON users.id = login_sessions.user_id
                   WHERE token_hash = ? AND expires_at > ?""",
                (digest(token), int(time.time())),
            )
            .fetchone()
            if isinstance(token, str)
            else None
        )
    return g.user


def access_required(view):
    """Require a live authenticated session."""

    @wraps(view)
    def guarded(*args, **kwargs):
        if current_user() is None:
            abort(401, description="User not authenticated")
        return view(*args, **kwargs)

    return guarded


def csrf_required(view):
    """Require the session-bound token on an API mutation."""

    @wraps(view)
    def guarded(*args, **kwargs):
        expected = session.get("csrf")
        actual = request.headers.get("X-CSRF-Token", "")
        if not expected or not hmac.compare_digest(expected.encode(), actual.encode()):
            abort(403, description="Invalid CSRF token")
        return view(*args, **kwargs)

    return guarded


def csrf_token() -> str:
    """Create a token when the browser first requests one."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@api.get("/csrf")
@limiter.limit("60/minute")
def csrf():
    return jsonify(csrf_token=csrf_token())


def payload() -> dict:
    """Require a JSON object."""
    if not request.is_json:
        abort(415, description="Expected application/json")
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400, description="Expected a JSON object")
    return data


def field(data: dict, name: str, maximum: int, *, strip: bool = True) -> str:
    """Read a required string with a size limit."""
    value = data.get(name)
    if not isinstance(value, str):
        abort(400, description=f"{name} must be a string")
    value = value.strip() if strip else value
    if not value or len(value) > maximum:
        abort(400, description=f"{name} must contain 1 to {maximum} characters")
    return value


def revoke(conn: sqlite3.Connection) -> None:
    """Delete the session represented by the current cookie."""
    token = session.get("sid")
    if isinstance(token, str):
        conn.execute("DELETE FROM login_sessions WHERE token_hash = ?", (digest(token),))


def issue_session(conn: sqlite3.Connection, user_id: int) -> str:
    """Rotate the server token inside the caller's transaction."""
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    expires = now + int(current_app.permanent_session_lifetime.total_seconds())
    revoke(conn)
    conn.execute("DELETE FROM login_sessions WHERE expires_at <= ?", (now,))
    conn.execute("INSERT INTO login_sessions VALUES (?, ?, ?)", (digest(token), user_id, expires))
    return token


def activate_session(token: str) -> None:
    """Update cookie state after the database transaction commits."""
    session.clear()
    session.permanent = True
    session["sid"] = token
    csrf_token()


def create_account(*, sign_in: bool) -> dict:
    """Create an account and general room membership atomically."""
    data = payload()
    username = field(data, "username", 32)
    full_name = field(data, "full_name", 100)
    password = field(data, "password", 256, strip=False)
    if not USERNAME.fullmatch(username):
        abort(400, description="Username must be 3 to 32 letters, numbers, or underscores")
    if len(password) < 12:
        abort(400, description="Password must be at least 12 characters")
    password_hash = generate_password_hash(password)
    conn = db()
    try:
        with conn:
            user_id = conn.execute(
                "INSERT INTO users (username, full_name, password_hash) VALUES (?, ?, ?)",
                (username, full_name, password_hash),
            ).lastrowid
            conn.execute(
                """INSERT OR IGNORE INTO conversations (id, name, description, created_by)
                   VALUES (1, 'General Chat', 'Welcome to the general chat room', ?)""",
                (user_id,),
            )
            conn.execute(
                "INSERT INTO conversation_members (conversation_id, user_id) VALUES (1, ?)",
                (user_id,),
            )
            if sign_in:
                token = issue_session(conn, user_id)
    except sqlite3.IntegrityError as error:
        if error.sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE" and "users.username" in str(error):
            abort(400, description="Username already exists")
        raise
    if sign_in:
        activate_session(token)
    return {"id": user_id, "username": username, "full_name": full_name}


@api.post("/register")
@limiter.limit("5/minute")
@csrf_required
def register():
    user = create_account(sign_in=True)
    return jsonify(
        message="User registered successfully", user_id=user["id"], username=user["username"]
    ), 201


@api.post("/login")
@limiter.limit("8/minute")
@csrf_required
def login():
    data = payload()
    username = field(data, "username", 256)
    password = field(data, "password", 256, strip=False)
    conn = db()
    user = conn.execute(
        "SELECT id, username, full_name, password_hash FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    stored = user["password_hash"] if user else DUMMY_HASH
    legacy = re.fullmatch(r"[a-f0-9]{64}", stored) is not None
    if legacy:
        valid = hmac.compare_digest(digest(password), stored)
        replacement = generate_password_hash(password) if valid else None
        if not valid:
            check_password_hash(DUMMY_HASH, password)
    else:
        valid = check_password_hash(stored, password)
        replacement = None
    if not user or not valid:
        abort(401, description="Invalid username or password")
    with conn:
        if replacement:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
                (replacement, user["id"], stored),
            )
        conn.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (user["id"],))
        token = issue_session(conn, user["id"])
    activate_session(token)
    return jsonify(
        message="Login successful",
        user={key: user[key] for key in ("id", "username", "full_name")},
    )


@api.post("/logout")
@csrf_required
def logout():
    with db() as conn:
        revoke(conn)
    session.clear()
    return jsonify(message="Logged out successfully")


@api.get("/check-auth")
def check_auth():
    user = current_user()
    if user is None:
        return jsonify(authenticated=False), 401
    return jsonify(authenticated=True, user=dict(user))


@api.get("/users")
@access_required
def users():
    rows = db().execute(
        "SELECT id, username, full_name, created_at, last_login FROM users ORDER BY username"
    )
    return jsonify(users=[dict(row) for row in rows])


@api.post("/users")
@limiter.limit("5/minute")
@access_required
@csrf_required
def add_user():
    user = create_account(sign_in=False)
    return jsonify(message="User added to chat successfully", user=user), 201


def id_parameter(name: str, default: int) -> int:
    """Parse a nonnegative SQLite integer without overflowing."""
    raw = request.args.get(name)
    if raw is None:
        return default
    if len(raw) > 19 or not re.fullmatch(r"[0-9]+", raw) or int(raw) > MAX_SQLITE_ID:
        abort(400, description=f"Invalid {name}")
    return int(raw)


def protected_recipient(recipient: int) -> int:
    """Validate a private recipient identifier."""
    if recipient > MAX_SQLITE_ID:
        abort(404, description="Recipient not found")
    return recipient


@api.get("/messages")
@api.get("/private-messages/<int:recipient>")
@access_required
def messages(recipient: int | None = None):
    user_id = current_user()["id"]
    limit = id_parameter("limit", 50)
    if not 1 <= limit <= 100 or {"since", "before"} <= request.args.keys():
        abort(400, description="Invalid pagination parameters")
    incoming = "since" in request.args
    before = id_parameter("before", MAX_SQLITE_ID)
    if "before" in request.args:
        before -= 1
    since = id_parameter("since", 0)
    if recipient is None:
        participants = "m.recipient_id IS NULL"
        args = ()
    else:
        protected_recipient(recipient)
        participants = (
            "((m.sender_id = ? AND m.recipient_id = ?) OR (m.sender_id = ? AND m.recipient_id = ?))"
        )
        args = (user_id, recipient, recipient, user_id)
    cursor = "m.id > ?" if incoming else "m.id <= ?"
    order = "ASC" if incoming else "DESC"
    # SQL fragments are fixed predicates and ordering constants, with request values bound.
    query = f"""
        SELECT m.id, m.content, m.created_at AS timestamp,
               u.username AS sender, u.full_name AS sender_name, m.sender_id
        FROM messages m JOIN users u ON m.sender_id = u.id
        WHERE {participants} AND {cursor} ORDER BY m.id {order} LIMIT ?
    """  # nosec B608
    rows = db().execute(query, (*args, since if incoming else before, limit + 1)).fetchall()
    items = [dict(row) for row in rows[:limit]]
    if not incoming:
        items.reverse()
    if recipient is None:
        for item in items:
            item.pop("sender_id")
    return jsonify(messages=items, has_more=len(rows) > limit)


def message_actor() -> str:
    """Rate limit by authenticated user when available."""
    user = current_user()
    return f"user:{user['id']}" if user else get_remote_address()


@api.post("/messages")
@api.post("/private-messages/<int:recipient>")
@limiter.shared_limit("30/minute", scope="send-message", key_func=message_actor)
@access_required
@csrf_required
def send_message(recipient: int | None = None):
    content = field(payload(), "content", MAX_MESSAGE)
    conn = db()
    if (
        recipient is not None
        and not conn.execute(
            "SELECT id FROM users WHERE id = ?", (protected_recipient(recipient),)
        ).fetchone()
    ):
        abort(404, description="Recipient not found")
    with conn:
        message_id = conn.execute(
            "INSERT INTO messages (sender_id, recipient_id, content) VALUES (?, ?, ?)",
            (current_user()["id"], recipient, content),
        ).lastrowid
    return jsonify(
        message="Private message sent successfully" if recipient else "Message sent successfully",
        message_id=message_id,
    ), 201


@api.get("/conversations")
@access_required
def conversations():
    user_id = current_user()["id"]
    rows = db().execute(
        """SELECT u.id AS user_id, u.username, u.full_name,
                  MAX(m.created_at) AS last_message_time
           FROM messages m
           JOIN users u ON u.id = CASE WHEN m.sender_id = ? THEN m.recipient_id ELSE m.sender_id END
           WHERE (m.sender_id = ? OR m.recipient_id = ?) AND m.recipient_id IS NOT NULL
           GROUP BY u.id ORDER BY last_message_time DESC, u.id""",
        (user_id, user_id, user_id),
    )
    return jsonify(conversations=[dict(row) for row in rows])
