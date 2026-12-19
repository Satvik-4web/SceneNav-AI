FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
RUN SCENAV_RELEASE_BUILD=1 npm run build

FROM caddy:2.10-alpine AS gateway
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=frontend /build/dist /srv
COPY frontend/public/*.svg frontend/public/*.jpg /srv/
COPY frontend/public/data/research /srv/data/research

FROM python:3.12-slim-bookworm AS api
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 scenenav && useradd --uid 10001 --gid 10001 --no-create-home scenenav \
    && install -d -o scenenav -g scenenav -m 0700 /var/lib/scenenav/jobs
COPY --chown=scenenav:scenenav backend/app ./backend/app
COPY --chown=scenenav:scenenav frontend/public/data ./data
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
USER scenenav
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005", "--workers", "1", "--timeout-graceful-shutdown", "30", "--no-proxy-headers"]
