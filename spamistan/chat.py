"""General chat and direct-message routes."""

from flask import Blueprint, abort, jsonify, request
from flask_limiter.util import get_remote_address

from .api import (
    MAX_MESSAGE,
    MAX_SQLITE_ID,
    access_required,
    csrf_required,
    current_user,
    field,
    id_parameter,
    limiter,
    payload,
)
from .api import (
    user_id as signed_in_id,
)
from .storage import db

chat = Blueprint("chat", __name__, url_prefix="/api")


def protected_recipient(recipient: int) -> int:
    """Validate a private recipient identifier."""
    if recipient > MAX_SQLITE_ID:
        abort(404, description="Recipient not found")
    return recipient


@chat.get("/messages")
@chat.get("/private-messages/<int:recipient>")
@access_required
def messages(recipient: int | None = None):
    user_id = signed_in_id()
    limit = id_parameter("limit", 50)
    if not 1 <= limit <= 100 or len(set(request.args) & {"after", "since", "before"}) > 1:
        abort(400, description="Invalid pagination parameters")
    incoming = "since" in request.args or "after" in request.args
    before = id_parameter("before", MAX_SQLITE_ID)
    if "before" in request.args:
        before -= 1
    since = id_parameter("after" if "after" in request.args else "since", 0)
    if recipient is None:
        participants = "m.recipient_id IS NULL"
        args: tuple[int, ...] = ()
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


@chat.post("/messages")
@chat.post("/private-messages/<int:recipient>")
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
            (signed_in_id(), recipient, content),
        ).lastrowid
    return jsonify(
        message="Private message sent successfully" if recipient else "Message sent successfully",
        message_id=message_id,
    ), 201


@chat.get("/conversations")
@access_required
def conversations():
    user_id = signed_in_id()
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
