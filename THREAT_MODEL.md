# Threat model

## Assets and actors

The app protects account credentials, session state, the user directory, private messages, and availability. Actors include anonymous visitors, authenticated users, cross-site web content, the operator, and anyone who gains filesystem access on the host.

## Trust boundaries

The browser sends untrusted input across the HTTPS boundary to Flask. Flask checks the signed session cookie and its matching SQLite row before accessing chat data. JavaScript only receives data authorized for the current user. The app process writes to the mounted SQLite data directory. A trusted reverse proxy terminates TLS when deployed with Gunicorn. The browser fetches icon styles and fonts from the named CDN in the CSP.

| STRIDE | Threat | Mitigation | Residual risk |
| --- | --- | --- | --- |
| Spoofing | Password guessing or replay of a copied cookie | Scrypt, rate limits, TLS, revocation and expiry | A copied live cookie can be used until expiry or revocation |
| Tampering | Cross-origin writes, SQL manipulation or impersonated message sender | CSRF check, parameterized SQL, session-derived sender | The operator can modify SQLite directly |
| Repudiation | A logged-in user disputes sending a message | Message records keep sender ID and timestamp | No immutable audit log |
| Information disclosure | Anonymous chat reads, cross-account private history, client script injection or database disclosure | Authenticated reads, participant checks, DOM text rendering, CSP, volume permissions | Operators and backups can read plaintext messages |
| Denial of service | Oversize bodies, repeated logins, chat flooding | Body and field bounds, Flask-Limiter, bounded cursor pages | Single-node limits and SQLite write capacity |
| Elevation of privilege | Public signing key or untrusted forwarded client address | Production key required, opaque session tokens and explicit proxy trust | An incorrect proxy-hop configuration can undermine IP-based limits |
