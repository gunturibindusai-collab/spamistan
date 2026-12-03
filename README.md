# Spamistan

Spamistan is a small Flask and vanilla JavaScript chat app with a general room and private conversations. This fork is maintained by Bindusai Gunturi and builds on [Ashwin's original Spamistan](https://github.com/Iamashwink/spamistan).

<!-- Add screenshots of the sign-in screen and general chat here. -->

```mermaid
flowchart LR
    Browser["Browser (HTML, CSS, JavaScript)"]
    Flask["Flask application factory"]
    API["Authentication and chat API"]
    DB[("SQLite volume")]
    Browser <-->|"Same-origin requests and signed cookie"| Flask
    Flask --> API
    API -->|"Accounts, sessions and messages"| DB
```

## Local setup

Use Python 3.12 and open [Spamistan on localhost](http://127.0.0.1:5000) after starting the server.

```bash
git clone --branch security-hardening https://github.com/gunturibindusai-collab/spamistan.git
cd spamistan
python -m venv .venv
```

Activate with `source .venv/bin/activate` on Linux/macOS or `.venv\Scripts\Activate.ps1` in PowerShell.

```bash
python -m pip install --require-hashes -r requirements.txt
python app.py
```

## Docker

For a local HTTP demo, override the image's production mode and publish the port only to loopback.

```bash
docker build -t spamistan .
docker run --rm -p 127.0.0.1:5000:5000 -v spamistan-data:/data -e SPAMISTAN_ENV=development spamistan
```

For production use a TLS-terminating proxy, keep the app port private, and pass a random key through the deployment environment. Mount a local data volume writable by UID 10001 and back it up. For a read-only root filesystem, use Docker's `--read-only` flag with a writable temporary filesystem at `/tmp`. Chat bodies are stored in plaintext in SQLite. Protect the volume and backups with filesystem permissions and storage encryption where needed. A host bind mount must be provisioned with the right permissions before startup.

| Setting | Behavior |
| --- | --- |
| `SPAMISTAN_ENV` | `development` by default with the local launcher, `production` in the image |
| `SECRET_KEY` | Required in production. Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `SPAMISTAN_DATABASE` | File path. Defaults to `chat_app.db` under the working directory, or `/data/chat_app.db` in Docker |
| `SPAMISTAN_PROXY_HOPS` | Defaults to 0. Set the exact number of trusted proxy hops only when the app is unreachable directly |
| `RATELIMIT_STORAGE_URI` | Defaults to in-process memory for the single-worker deployment |

See [the example environment file](.env.example). The local launcher reads exported environment variables. `GET /health` probes the app and database connection. Existing SQLite accounts and messages remain available. During migration, old browser sessions must sign in again. Legacy hashes upgrade when their owners sign in successfully.

## Security checks

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=spamistan --cov-fail-under=81
python -m bandit -r spamistan app.py
python -m pip_audit -r requirements.txt --no-deps --disable-pip
```

### Vulnerabilities found and fixed

| Findings from the baseline | Mitigations |
| --- | --- |
| [SP-01, SP-02 and SP-06](SECURITY_AUDIT.md#findings) | Production signing key, salted scrypt with migration, revocable expiring sessions, and HTTPS cookie flags |
| [SP-03 and SP-04](SECURITY_AUDIT.md#findings) | Authenticated chat reads, session-derived identity, same-origin requests, and CSRF tokens |
| [SP-05 and SP-08](SECURITY_AUDIT.md#findings) | DOM text rendering, explicit CSP and headers, and generic error responses |
| [SP-12](SECURITY_AUDIT.md#findings) | POST fallback keeps credentials out of the URL when JavaScript is unavailable |
| [SP-07 and SP-09](SECURITY_AUDIT.md#findings) | Rate limits, bounded input and history, SQLite transactions, and explicit storage |
| [SP-10 and SP-11](SECURITY_AUDIT.md#findings) | Hash-verified runtime pins, dependency scans, and a non-root Gunicorn image with a restricted build context |

See the [security policy](SECURITY.md), [threat model](THREAT_MODEL.md), [design decisions](docs/DECISIONS.md), and [changelog](CHANGELOG.md).
