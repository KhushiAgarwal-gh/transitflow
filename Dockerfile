# Multi-stage production Dockerfile for TransitFlow (Frontend + Backend)
# Works seamlessly on Hugging Face Spaces (port 7860), Railway, Fly.io, or any Docker host.

# ---------- Stage 1: Build React + Vite Frontend ----------
FROM node:20-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
# Empty base URL = same-origin /api/* calls (zero CORS issues in single-container mode)
ENV VITE_API_BASE_URL=""
RUN npm run build

# ---------- Stage 2: FastAPI Backend + Static Frontend ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    AUTO_SEED_DEMO=true \
    CORS_ORIGINS="*" \
    SAMPLE_CSV_PATH=/app/data/sample_data.csv \
    STATIC_DIR=/app/frontend_dist \
    PORT=7860

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces requires non-root UID 1000
RUN useradd -m -u 1000 user

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY --chown=user:user backend /app/backend
COPY --chown=user:user data/sample_data.csv /app/data/sample_data.csv
COPY --from=frontend-builder --chown=user:user /frontend/dist /app/frontend_dist
RUN chown -R user:user /app

USER user
WORKDIR /app/backend

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
