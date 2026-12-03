# Spamistan security audit

Baseline: `6d900ea` on the fork. Line references are to this snapshot. Verification describes code inspection and expected defensive regression checks.

## Architecture

Flask serves three HTML pages and an explicit asset allowlist. Vanilla JavaScript handles forms, renders messages, and polls JSON APIs. Registration and login write to SQLite; login establishes a signed Flask session. The browser also caches a user identity and conversation metadata in localStorage. SQLite stores users, password hashes, general and private messages, and group membership. A null recipient denotes the general room. Private history queries constrain both participants using the server session. There is no deletion endpoint. SQL values are bound as parameters, and asset paths are allowlisted. The code contains no subprocess execution, unsafe deserialization, or Jinja rendering.

## Findings

| ID | Severity | Baseline evidence and verification | Fix | OWASP Top 10 (2021) |
| --- | --- | --- | --- | --- |
| SP-01 | Critical | `app.py:10,125-164,211-239` uses a public constant to sign sessions whose user IDs authorize writes. Inspect configuration and verify production rejects a missing or weak secret. | Require a high-entropy production key and issue revocable sessions. | A07 Identification and Authentication Failures |
| SP-02 | High | `app.py:83-89` hashes every password with unsalted SHA-256. Verify new stored hashes use scrypt and legacy accounts upgrade on login. | Salt and hash with scrypt and upgrade legacy hashes on successful login. | A02 Cryptographic Failures |
| SP-03 | High | `app.py:173-208,241-269` exposes general history and the user directory without authentication. Verify anonymous reads return 401. | Require a valid session for chat data. | A01 Broken Access Control |
| SP-04 | High | `app.py:17,91-166,169-172,209-239` enables credentialed CORS and does not validate a CSRF token on mutations. Verify absent or mismatched tokens are rejected and foreign origins receive no CORS grant. | Use same-origin requests and a session-bound CSRF token. | A01 Broken Access Control |
| SP-05 | High | `app.py:272-284` permits characters in usernames that reach a quoted inline JavaScript handler in `chat-script.js:406-417`. The escaping helper is for HTML text. Verify names are rendered as text and button handlers are registered in JavaScript. | Use DOM text and event listeners across dynamic views. | A03 Injection |
| SP-06 | Medium | `app.py:12-16,154-172` allows insecure cookies and has no explicit short session expiry or server-side logout revocation. `auth-script.js:286` and `chat-script.js:21` trust cached identity for navigation. | Configure cookie flags, expiry and revocation, and use the session API for browser identity. | A07 Identification and Authentication Failures |
| SP-07 | Medium | `app.py:91-168,209-239,352-394` has no route or message-size limits, and assumes parsed JSON objects with string fields. Verify bounds, unsupported media type, malformed objects, and throttling. | Bound payloads, validate types, and rate limit authentication and submissions. | A04 Insecure Design |
| SP-08 | Medium | `app.py:128-129,166-167,207-208` passes exceptions directly to clients. No response header policy is registered. Verify generic errors and security headers. | Log error types server-side and set browser security headers. | A05 Security Misconfiguration |
| SP-09 | Medium | `app.py:21-28,107-126` uses a relative, plaintext SQLite file and checks duplicates separately from insert. Inspect file location and verify duplicate requests map to stable errors. | Use explicit data path, transactions, connection cleanup and volume permissions. | A05 Security Misconfiguration |
| SP-10 | Medium | `requirements.txt:1-4` contains older direct pins and unpinned transitives. Compare before and after using pip-audit. | Update and pin runtime packages and audit in CI. | A06 Vulnerable and Outdated Components |
| SP-11 | Medium | `Dockerfile:1-12` uses the default root user, full context copy and Flask's development server. No health check or dockerignore is tracked. | Use Gunicorn, an explicit non-root user, a minimal copy and health check. | A05 Security Misconfiguration |
| SP-12 | Medium | `login.html:53,79` leaves both password forms on the browser's default GET method if JavaScript is unavailable. Inspect the form method and test that the fallback does not put form fields in the request URL. | Declare POST for both HTML forms. | A02 Cryptographic Failures |

The Flask launcher already sets debug to false. Existing private-message queries use the signed session identity and parameterized SQL. Message text was escaped before HTML insertion; SP-05 concerns the JavaScript attribute context.

## Baseline scans

The tracked history contains the original Flask signing constant. Rotate it anywhere it was used. Gitleaks and TruffleHog were unavailable locally, so a dedicated history scan was not performed. See scan results below when available.

## Scan output summary

```text
Baseline Bandit 1.9.4
B105 at app.py:10  Low severity / Medium confidence
B104 at app.py:530 Medium severity / Medium confidence
Total: 2 findings

Baseline pip-audit 2.10.1
Found 33 known vulnerabilities in 4 packages (output includes duplicate advisory rows).
Flask 2.3.3       PYSEC-2026-2151
Flask-Cors 4.0.0  PYSEC-2024-71, PYSEC-2024-271, PYSEC-2026-1383, PYSEC-2026-1384, PYSEC-2026-1385
Werkzeug 2.3.7    PYSEC-2023-221, PYSEC-2026-1860, PYSEC-2026-2043, PYSEC-2026-2044,
                  PYSEC-2026-2045, PYSEC-2026-2046, PYSEC-2026-2320, PYSEC-2026-3417, PYSEC-2026-4312
Requests 2.31.0   PYSEC-2026-1872, PYSEC-2026-1873, PYSEC-2026-2275

Hardened Bandit
No issues identified. One fixed-fragment SQL statement has a B608 annotation.
All request-provided values in that statement are bound SQLite parameters.

Hardened pip-audit
No known vulnerabilities found in the pinned runtime set, including the Linux Gunicorn pin.
```

The Bandit bind alert concerns the baseline Flask development launcher. The hardened local launcher binds to loopback. Container Gunicorn uses an internal listener for Docker networking. The scan reflects the advisory data available when run.
