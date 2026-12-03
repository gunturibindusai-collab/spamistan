# Design decisions

- Keep SQLite and preserve the existing schema. Use transactions, WAL and one connection per request. The default deployment is one container with a persistent local volume. It fits the existing single-service design and keeps migration simple.
- Keep Flask's signed cookie and bind it to a random, expiring SQLite session. Only a hash of the random session token is stored server-side. This provides explicit logout revocation without adding a session service.
- Upgrade a legacy SHA-256 password after a successful login. Existing passwords continue to work within the login input bound. New accounts require at least 12 characters.
- Keep the API and frontend on one origin. Use a short CSP allowlist for the existing icon-font CDN and a session-bound token for mutations.
- Use one threaded Gunicorn worker with in-memory request limiting. Use a compatible shared limiter backend and install its client dependencies before scaling to multiple workers. Trust forwarded addresses only with an explicitly configured and isolated proxy chain.
- Require an operator-supplied secret and secure cookies in production. Local development supports loopback HTTP using an ephemeral key if none is supplied.
- Keep private chat participant checks and store sender IDs from the session. Preserve account creation by authenticated users through the existing account endpoint.
- Use IDs as stable cursors. The unparameterized history response now returns the latest 50 messages, with a UI control for older pages and incremental polling for new messages.
- Rely on deployment storage and backup controls for encryption at rest. SQLite retains readable message bodies to preserve existing chat behavior.
