"""Spamistan application factory and HTTP policy."""

import logging
import time
import uuid
from pathlib import Path

from flask import Blueprint, Flask, abort, g, jsonify, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .api import auth, current_user, limiter
from .chat import chat
from .config import configure_secret, settings
from .rooms import SCHEMA as ROOM_SCHEMA
from .rooms import rooms
from .storage import close_db, db, init_db

ROOT = Path(__file__).resolve().parent.parent
ASSETS = {
    "direct.html",
    "chat.js",
    "ui.js",
    "state.js",
    "api.js",
    "shared.css",
    "login.html",
    "chat.html",
    "login-styles.css",
    "chat-styles.css",
    "auth-script.js",
    "chat-script.js",
    "api-client.js",
}
CSP = (
    "default-src 'none'; script-src 'self'; connect-src 'self'; "
    "style-src 'self' https://cdnjs.cloudflare.com; font-src https://cdnjs.cloudflare.com; "
    "img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


def create_app(overrides: dict | None = None) -> Flask:
    """Create the app and initialize its database."""
    app = Flask(__name__, static_folder=None)
    app.logger.setLevel(logging.INFO)
    app.config.from_mapping(settings())
    app.config.update(overrides or {})
    configure_secret(app.config)
    hops = app.config["TRUSTED_PROXY_HOPS"]
    if hops < 0:
        raise ValueError("SPAMISTAN_PROXY_HOPS must be nonnegative")
    if hops:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops)  # type: ignore[method-assign]
    limiter.init_app(app)
    app.register_blueprint(auth)
    app.register_blueprint(chat)
    app.register_blueprint(rooms)
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
        db().executescript(ROOM_SCHEMA)

    health_routes = Blueprint("health", __name__)

    @health_routes.get("/health")
    def health():
        db().execute("SELECT 1 FROM users LIMIT 1")
        return jsonify(status="ok")

    app.register_blueprint(health_routes)

    @app.get("/")
    @app.get("/index.html")
    def home():
        return redirect("/chat.html" if current_user() else "/login.html")

    @app.get("/<path:path>")
    def frontend(path):
        if path == "channels.html":
            return redirect("/chat.html")
        if path not in ASSETS:
            abort(404)
        if path in {"chat.html", "direct.html"} and not current_user():
            return redirect("/login.html")
        return send_from_directory(ROOT, path)

    @app.errorhandler(HTTPException)
    def http_error(error):
        if error.code >= 500:
            app.logger.error("request_failed status=%s", error.code)
        response = error.get_response()
        response.set_data(
            app.json.dumps({"error": error.name if error.code >= 500 else error.description})
        )
        response.mimetype = "application/json"
        return response

    @app.errorhandler(Exception)
    def server_error(error):
        app.logger.error("request_failed exception_type=%s", type(error).__name__)
        return jsonify(error="Internal Server Error"), 500

    @app.before_request
    def start_request():
        g.started = time.perf_counter()
        g.request_id = uuid.uuid4().hex

    @app.after_request
    def security_headers(response):
        response.headers["X-Request-ID"] = g.request_id
        app.logger.info(
            app.json.dumps(
                {
                    "request_id": g.request_id,
                    "route": str(request.url_rule),
                    "latency_ms": round((time.perf_counter() - g.started) * 1000, 2),
                    "status": response.status_code,
                }
            )
        )
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if (
            request.path.startswith("/api/")
            or request.path.endswith(".html")
            or request.path == "/"
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
