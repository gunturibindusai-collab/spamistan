"""Environment-based settings."""

import os
import secrets
from datetime import timedelta
from pathlib import Path


def settings() -> dict:
    """Read settings without touching the filesystem."""
    environment = os.getenv("SPAMISTAN_ENV", "development")
    if environment not in {"development", "production"}:
        raise RuntimeError("SPAMISTAN_ENV must be development or production")
    production = environment == "production"
    return {
        "PRODUCTION": production,
        "TRUSTED_PROXY_HOPS": int(os.getenv("SPAMISTAN_PROXY_HOPS", "0")),
        "SECRET_KEY": os.getenv("SECRET_KEY"),
        "DATABASE": os.getenv("SPAMISTAN_DATABASE", str(Path.cwd() / "chat_app.db")),
        "SESSION_COOKIE_SECURE": production,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_REFRESH_EACH_REQUEST": False,
        "PERMANENT_SESSION_LIFETIME": timedelta(hours=8),
        "MAX_CONTENT_LENGTH": 32768,
        "RATELIMIT_HEADERS_ENABLED": True,
        "RATELIMIT_STORAGE_URI": os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    }


def configure_secret(config: dict) -> None:
    """Validate an operator-supplied key or create a local ephemeral one."""
    key = config["SECRET_KEY"]
    if config["PRODUCTION"] and (not key or len(key) < 32 or len(set(key)) < 12):
        raise RuntimeError("Production requires a random SECRET_KEY of at least 32 characters")
    if not key:
        config["SECRET_KEY"] = secrets.token_hex(32)
