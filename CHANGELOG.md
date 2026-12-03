# Changelog

## Unreleased

- The chat page opens the channel workspace. General and private conversations remain available through its header.

- Add channels, presence, editable posts, reactions, search, profiles and activity charts.
- Add explainable spam flags and an optional SMS classifier.
- Preserve general and private chat routes and add the after cursor alias.
- Add Compose, demo data, frontend modules and development tooling.

- Authenticated chat reads and added revocable eight-hour sessions, CSRF protection, and request throttling.
- Added salted scrypt password storage with migration on successful legacy login.
- Added cursor-based chat history, incremental polling, input limits, security headers and safe JSON errors.
- Split the Flask app into an application factory, API blueprint, storage and configuration modules.
- Added a non-root Gunicorn container, health checks, pinned runtime dependencies and security CI.
- Documented the baseline audit, threat model, reporting policy and deployment decisions.
