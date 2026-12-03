from concurrent.futures import ThreadPoolExecutor

from test_api import app, post, signup  # noqa: F401

from spam import reasons


def test_channels(app):
    alice, bob = app.test_client(), app.test_client()
    signup(alice)
    signup(bob, "bob")
    room = post(alice, "/api/rooms", {"name": "Workshop"}).json["id"]
    path = f"/api/rooms/{room}"
    assert post(alice, "/api/rooms", {"name": "Workshop"}).status_code == 409
    assert bob.get(path + "/messages").status_code == 403
    assert post(bob, path + "/join", {}).status_code == 200
    assert bob.get("/api/rooms").json["rooms"][0]["joined"]
    assert any(u["typing"] for u in post(bob, path + "/presence", {"typing": True}).json["users"])
    for invalid in ("", "a" * 2001):
        assert post(alice, path + "/messages", {"content": invalid}).status_code == 400
    for message in ("hello 🌿", "hello 🌿"):
        saved = post(alice, path + "/messages", {"content": message}).json
    assert "duplicate" in saved["reasons"]
    assert post(alice, "/api/spam-check", {"room": room, "content": "hello 🌿"}).json["reasons"]
    target = path + "/messages/" + str(saved["id"])
    assert post(bob, target + "/edit", {"content": "test"}).status_code == 403
    assert post(alice, target + "/edit", {"content": "updated"}).status_code == 200
    assert post(bob, target + "/react", {"emoji": "👍"}).status_code == 200
    result = alice.get(path + "/messages?q=updated").json["messages"][0]
    assert result["reactions"][0]["count"] == 1
    assert post(bob, target + "/react", {"emoji": "👍"}).status_code == 200
    assert alice.get(path + "/messages?after=1&limit=1").json["messages"][0]["content"] == "updated"
    assert alice.get(path + "/messages?before=2").json["messages"][0]["content"] == "hello 🌿"
    assert post(alice, "/api/profile", {"full_name": "Alice A"}).json["full_name"] == "Alice A"
    assert alice.get("/api/stats").json["rooms"][0]["messages"] == 2
    assert post(alice, target + "/delete", {}).status_code == 200
    assert not alice.get(path + "/messages?q=updated").json["messages"]


def test_spam_rules():
    assert reasons("HELLO HELLO HELLO HELLO", ["x"] * 5) == ["flood", "all caps", "repetition"]
    assert reasons("https://example.com https://example.org", []) == ["link density"]
    assert not reasons("A useful message", [])


def test_concurrent_storage(app):
    from spamistan.storage import db

    def insert(i):
        with app.app_context(), db() as conn:
            conn.execute("INSERT INTO rooms(name) VALUES(?)", (str(i),))

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(insert, range(12)))
    with app.app_context():
        assert db().execute("SELECT count(*) FROM rooms").fetchone()[0] == 12
