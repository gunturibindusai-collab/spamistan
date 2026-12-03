"""SQLite channel history and reaction queries."""

from .storage import db


def rows(sql: str, args: tuple = ()) -> list[dict]:
    return [dict(row) for row in db().execute(sql, args)]


def history_page(
    room: int, before: int, after: int, limit: int, query: str, forward: bool
) -> list[dict]:
    """Return a chronological page with its reaction counts."""
    posts = rows(
        """SELECT p.*,u.username,u.full_name FROM posts p JOIN users u ON u.id=p.user
        WHERE room=? AND p.id>? AND p.id<? AND instr(lower(content),lower(?))>0 ORDER BY CASE WHEN ? THEN p.id END ASC, p.id DESC LIMIT ?""",
        (room, after, before, query, forward, limit),
    )
    for post in posts:
        post["reactions"] = rows(
            "SELECT emoji,count(*) AS count FROM reactions WHERE post=? GROUP BY emoji",
            (post["id"],),
        )
    return sorted(posts, key=lambda post: post["id"])
