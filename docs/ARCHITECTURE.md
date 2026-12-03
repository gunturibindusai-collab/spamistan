# Spamistan architecture

The browser loads same-origin HTML, CSS and JavaScript from Flask's explicit asset list. The factory configures routes, initializes SQLite, and closes the request-local connection after every request. Gunicorn runs the factory in Docker.

Auth routes register users, verify passwords, issue signed cookies backed by expiring SQLite sessions, and expose a CSRF token. Browser mutations use JSON and the X-CSRF-Token header. The users table holds account names and password hashes. General messages have a null recipient; direct messages have a recipient and are visible to the two participants. The browser polls by message ID and requests older history with a before cursor. SQLite WAL and short transactions serialize writes. /health probes the database.

The development branch extends this baseline with channel membership, presence and room history. Channel messages use their own table so existing general and direct histories keep their original meaning.

## Channel data flow

The chat page loads the channel controller, rendering helpers, in-memory state and JSON request module. General and direct chat are available at /direct.html. The server dispatches account requests to the auth blueprint, legacy conversations to chat, channel operations to rooms and the database probe to health. A request ID and elapsed time identify each request in the application log.

Each room has many members and posts. Membership records keep the last heartbeat and typing expiry. Posts retain the author, Unix creation time, optional edit time and spam reasons. A reaction is unique per message, member and emoji. Channel history is queried in the repository layer with bounded ID cursors and optional text filtering. Profile edits update the existing users table. Activity is aggregated from channel posts and recent member heartbeats. Schema initialization adds tables to an existing SQLite database.
