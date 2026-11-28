FROM node:24-slim AS frontend-build

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /frontend

# Install from the lockfile first so this layer is cached until dependencies change.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build


FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY docker/requirements.txt ./
COPY docker/wheelhouse/ ./wheelhouse/
# Use the pre-downloaded linux/amd64 wheels when present; otherwise fall back
# to the normal package index (e.g. on another architecture or a fresh clone).
RUN if ls /app/wheelhouse/*.whl >/dev/null 2>&1; then \
      pip install --no-cache-dir --no-index --find-links=/app/wheelhouse -r requirements.txt; \
    else \
      pip install --no-cache-dir -r requirements.txt; \
    fi

COPY app/ ./app/
COPY scripts/ ./scripts/
COPY web/ ./web/
COPY --from=frontend-build /frontend/out ./frontend/out

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
