"""Populate the configured database with a demo room through the public API."""

import secrets

from spamistan import create_app


def seed() -> None:
    app = create_app()
    client = app.test_client()

    def submit(endpoint: str, data: dict) -> dict:
        token = client.get("/api/csrf").json["csrf_token"]
        response = client.post("/api/" + endpoint, json=data, headers={"X-CSRF-Token": token})
        if response.status_code >= 400:
            raise RuntimeError(response.json["error"])
        return response.json

    suffix = secrets.token_hex(3)
    name = "demo_" + suffix
    password = secrets.token_urlsafe(16)
    submit("register", {"username": name, "full_name": "Demo Host", "password": password})
    room = submit("rooms", {"name": "Welcome " + suffix})
    endpoint = f"rooms/{room['id']}"
    submit(
        endpoint + "/messages", {"content": "Welcome to the **workshop**! Introduce yourself here."}
    )
    submit(
        "register",
        {
            "username": "guest_" + suffix,
            "full_name": "Demo Guest",
            "password": secrets.token_urlsafe(16),
        },
    )
    submit(endpoint + "/join", {})
    submit(
        endpoint + "/messages", {"content": "Hello! I am exploring channel history and reactions."}
    )
    print("Demo sign-in:", name, password)


if __name__ == "__main__":
    seed()
