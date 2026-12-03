# Spamistan architecture

The browser loads same-origin HTML, CSS and JavaScript from Flask's explicit asset list. The factory configures routes, initializes SQLite, and closes the request-local connection after every request. Gunicorn runs the factory in Docker.

Auth routes register users, verify passwords, issue signed cookies backed by expiring SQLite sessions, and expose a CSRF token. Browser mutations use JSON and the X-CSRF-Token header. The users table holds account names and password hashes. General messages have a null recipient; direct messages have a recipient and are visible to the two participants. The browser polls by message ID and requests older history with a before cursor. SQLite WAL and short transactions serialize writes. /health probes the database.

The development branch extends this baseline with channel membership, presence and room history. Channel messages use their own table so existing general and direct histories keep their original meaning.
