FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install --require-hashes -r requirements.txt

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SPAMISTAN_ENV=production \
    SPAMISTAN_DATABASE=/data/chat_app.db

WORKDIR /app
COPY --from=build /install /usr/local
RUN groupadd --gid 10001 spamistan \
    && useradd --uid 10001 --gid 10001 --no-create-home spamistan \
    && install -d -m 0700 -o spamistan -g spamistan /data

COPY scripts/ ./scripts/
COPY spam/ ./spam/
COPY channels.html shared.css api.js chat.js ui.js state.js ./
COPY spamistan/ ./spamistan/
COPY index.html login.html chat.html login-styles.css chat-styles.css api-client.js auth-script.js chat-script.js ./
USER 10001:10001
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:5000/health', timeout=2).close()"]
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--umask", "0o077", "spamistan:create_app()"]
