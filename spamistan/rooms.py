"""Channel, profile and activity routes."""

from flask import Blueprint, abort, jsonify, request

from spam import reasons

from .api import (
    MAX_SQLITE_ID,
    access_required,
    csrf_required,
    current_user,
    field,
    id_parameter,
    payload,
)
from .storage import db

rooms = Blueprint("rooms", __name__, url_prefix="/api")
SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS members(room INTEGER REFERENCES rooms(id), user INTEGER REFERENCES users(id), seen INTEGER DEFAULT 0, typing INTEGER DEFAULT 0, PRIMARY KEY(room,user));
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT, room INTEGER REFERENCES rooms(id), user INTEGER REFERENCES users(id), content TEXT NOT NULL, created INTEGER DEFAULT (unixepoch()), edited INTEGER, flags TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS posts_room ON posts(room,id);
CREATE TABLE IF NOT EXISTS reactions(post INTEGER REFERENCES posts(id) ON DELETE CASCADE, user INTEGER REFERENCES users(id), emoji TEXT, PRIMARY KEY(post,user,emoji));
"""


def rows(sql: str, args: tuple = ()) -> list[dict]:
    return [dict(row) for row in db().execute(sql, args)]


def uid() -> int:
    return current_user()["id"]


def member(room: int) -> None:
    if not db().execute("SELECT 1 FROM members WHERE room=? AND user=?", (room, uid())).fetchone():
        abort(403, description="Join the room first")


@rooms.get("/rooms")
@access_required
def list_rooms():
    return jsonify(
        rooms=rows(
            "SELECT r.*, m.user IS NOT NULL AS joined FROM rooms r LEFT JOIN members m ON r.id=m.room AND m.user=? ORDER BY name",
            (uid(),),
        )
    )


@rooms.post("/rooms")
@access_required
@csrf_required
def create_room():
    name = field(payload(), "name", 64)
    with db() as conn:
        cursor = conn.execute("INSERT INTO rooms(name) VALUES(?) ON CONFLICT DO NOTHING", (name,))
        if not cursor.rowcount:
            abort(409, description="Room name is taken")
        room = cursor.lastrowid
        conn.execute("INSERT INTO members(room,user) VALUES(?,?)", (room, uid()))
    return jsonify(id=room, name=name), 201


@rooms.post("/rooms/<int:room>/join")
@access_required
@csrf_required
def join(room):
    with db() as conn:
        if not conn.execute("SELECT 1 FROM rooms WHERE id=?", (room,)).fetchone():
            abort(404)
        conn.execute("INSERT OR IGNORE INTO members(room,user) VALUES(?,?)", (room, uid()))
    return jsonify(joined=True)


@rooms.post("/rooms/<int:room>/presence")
@access_required
@csrf_required
def presence(room):
    member(room)
    typing = payload().get("typing") is True
    with db() as conn:
        conn.execute(
            "UPDATE members SET seen=unixepoch(),typing=CASE WHEN ? THEN unixepoch()+5 ELSE 0 END WHERE room=? AND user=?",
            (typing, room, uid()),
        )
    return jsonify(
        users=rows(
            "SELECT u.username,m.seen AS last_seen,m.seen>unixepoch()-45 AS online,m.typing>unixepoch() AS typing FROM members m JOIN users u ON u.id=m.user WHERE room=? ORDER BY u.username",
            (room,),
        )
    )


def recent(room: int) -> list[str]:
    return [
        row["content"]
        for row in rows(
            "SELECT content FROM posts WHERE room=? AND user=? AND created>=unixepoch()-30 ORDER BY id DESC LIMIT 10",
            (room, uid()),
        )
    ]


@rooms.post("/spam-check")
@access_required
@csrf_required
def spam_check():
    data = payload()
    content = field(data, "content", 2000)
    room = data.get("room")
    history = []
    if room is not None:
        if type(room) is not int or not 0 < room <= MAX_SQLITE_ID:
            abort(400)
        member(room)
        history = recent(room)
    return jsonify(reasons=reasons(content, history))


@rooms.post("/rooms/<int:room>/messages")
@access_required
@csrf_required
def send(room):
    member(room)
    content = field(payload(), "content", 2000)
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        flags = reasons(content, recent(room))
        cursor = conn.execute(
            "INSERT INTO posts(room,user,content,flags) VALUES(?,?,?,?)",
            (room, uid(), content, ", ".join(flags)),
        )
    return jsonify(id=cursor.lastrowid, reasons=flags), 201


@rooms.get("/rooms/<int:room>/messages")
@access_required
def history(room):
    member(room)
    limit = id_parameter("limit", 50)
    if not 1 <= limit <= 100:
        abort(400)
    after = id_parameter("after", 0)
    before = id_parameter("before", MAX_SQLITE_ID)
    query = request.args.get("q", "")
    order = "ASC" if "after" in request.args else "DESC"
    posts = rows(
        """SELECT p.*,u.username,u.full_name FROM posts p JOIN users u ON u.id=p.user
        WHERE room=? AND p.id>? AND p.id<? AND instr(lower(content),lower(?))>0 ORDER BY p.id """
        + order
        + " LIMIT ?",
        (room, after, before, query, limit),
    )
    for post in posts:
        post["reactions"] = rows(
            "SELECT emoji,count(*) AS count FROM reactions WHERE post=? GROUP BY emoji",
            (post["id"],),
        )
    return jsonify(messages=sorted(posts, key=lambda p: p["id"]))


@rooms.post("/rooms/<int:room>/messages/<int:post>/<action>")
@access_required
@csrf_required
def modify(room, post, action):
    member(room)
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT user FROM posts WHERE room=? AND id=?", (room, post)).fetchone()
        if not row:
            abort(404)
        if action == "react":
            emoji = field(payload(), "emoji", 8)
            if emoji not in ("👍", "❤️", "🎉"):
                abort(400)
            cur = conn.execute(
                "DELETE FROM reactions WHERE post=? AND user=? AND emoji=?", (post, uid(), emoji)
            )
            if not cur.rowcount:
                conn.execute("INSERT INTO reactions VALUES(?,?,?)", (post, uid(), emoji))
        elif action in ("edit", "delete"):
            if row["user"] != uid():
                abort(403)
            if action == "delete":
                conn.execute("DELETE FROM posts WHERE id=?", (post,))
            else:
                content = field(payload(), "content", 2000)
                prior = rows(
                    "SELECT content FROM posts WHERE room=? AND user=? AND created>=unixepoch()-30 AND id<>? ORDER BY id DESC LIMIT 10",
                    (room, uid(), post),
                )
                flags = reasons(content, [r["content"] for r in prior])
                conn.execute(
                    "UPDATE posts SET content=?,edited=unixepoch(),flags=? WHERE id=?",
                    (content, ", ".join(flags), post),
                )
        else:
            abort(404)
    return jsonify(ok=True)


@rooms.post("/profile")
@access_required
@csrf_required
def profile():
    name = field(payload(), "full_name", 100)
    with db() as conn:
        conn.execute("UPDATE users SET full_name=? WHERE id=?", (name, uid()))
    return jsonify(full_name=name)


@rooms.get("/stats")
@access_required
def stats():
    return jsonify(
        rooms=rows(
            """SELECT r.name,count(p.id) AS messages,coalesce(avg(p.flags<>''),0) AS spam_ratio FROM rooms r LEFT JOIN posts p ON p.room=r.id GROUP BY r.id ORDER BY r.name"""
        ),
        hours=rows(
            "SELECT strftime('%Y-%m-%d %H:00',created,'unixepoch') AS hour,count(*) AS messages FROM posts WHERE created>=unixepoch()-86400 GROUP BY hour ORDER BY hour"
        ),
        active_users=db()
        .execute("SELECT count(DISTINCT user) FROM members WHERE seen>unixepoch()-45")
        .fetchone()[0],
    )
