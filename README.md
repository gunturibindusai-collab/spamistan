# Spamistan

Spamistan is a Flask and vanilla JavaScript chat playground for exploring how a conversation app can recognize spam while keeping flagged messages visible. Maintained by Bindusai Gunturi, building on [Iamashwink's original Spamistan](https://github.com/Iamashwink/spamistan).

After signing in, the channel workspace opens. Choose **General & direct chat** to use the original conversations. Create or join a channel, see who's online, search messages, edit your posts, add emoji reactions and review aggregate activity. General chat and direct messaging retain their existing interface. The channel workspace supports dark mode, multiline messages, plain links and inline Markdown.

<!-- Screenshot placeholder: channel timeline and activity view on desktop and mobile. -->

```mermaid
flowchart LR
    Browser[Vanilla JavaScript] -->|JSON and session cookie| Flask[Flask blueprints]
    Flask --> DB[(SQLite)]
    Flask --> Scorer[Spam rules and optional classifier]
```

## Local setup

Use Python 3.12 and open [Spamistan on localhost](http://127.0.0.1:5000) after starting the server.

```bash
git clone --branch dev-improvements https://github.com/gunturibindusai-collab/spamistan.git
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


## Demo and development

Run `python -m scripts.seed` to create two disposable accounts, a room and a conversation. The script prints the host's sign-in details. Each invocation creates a new demo. For Docker Compose, run `docker compose up --build` and then `docker compose exec chat python -m scripts.seed`.

Set `SPAMISTAN_CLASSIFIER=1` to add the trained SMS classifier to the channel scorer. The default uses rules for repetitions, duplicate posts, flooding, link density and capital letters. To retrain, install scikit-learn, download the UCI SMS Spam Collection ZIP and run `python -m spam.train path/to/collection.zip`. See the [evaluation](spam/EVALUATION.md).

| Method | Route | Parameters | Response |
| --- | --- | --- | --- |
| GET | /health | none | status |
| GET, POST | /api/rooms | session, name on creation | rooms or new room |
| GET, POST | /api/rooms/{id}/messages | before, after, limit, q or content | history or saved ID |
| POST | /api/spam-check | content and optional room | reasons |
| GET | /api/stats | session | channel activity |

[Complete API and examples](docs/API.md) · [Architecture](docs/ARCHITECTURE.md) · [Decisions](docs/DECISIONS.md)

The `spamistan/` package contains the factory, configuration, routes and SQLite storage. `spam/` contains scoring, training and model data. Browser modules live alongside the HTML entry points. Integration and storage tests live under `tests/`.

Install the runtime first, then `python -m pip install -r requirements-dev.txt`. Run `make test` or `python -m pytest --cov=spamistan --cov=spam --cov-fail-under=85`. Run `make lint` for Ruff and mypy. Planned improvements include live event delivery and evaluation on consented, labeled chat data.
