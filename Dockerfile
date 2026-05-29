# ─────────────────────────────────────────────────────────────
#  Dockerfile — Healthcare Platform Backend
#  Multi-stage build:
#    Stage 1 (builder) → pip install करतो
#    Stage 2 (final)   → फक्त compiled packages copy करतो
#                        (image size कमी होतो)
# ─────────────────────────────────────────────────────────────

# ── Stage 1: Builder ──────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app

# System dependencies (psycopg2 साठी libpq लागते)
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# pip packages install करा (requirements आधी copy — cache reuse होतो)
COPY requirements.txt .
RUN pip install --upgrade pip \
 && pip install --prefix=/install --no-cache-dir -r requirements.txt


# ── Stage 2: Final Image ──────────────────────────────────────
FROM python:3.11-slim

WORKDIR /app

# Runtime साठी फक्त libpq लागते (gcc नाही)
RUN apt-get update && apt-get install -y \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Builder मधून installed packages copy करा
COPY --from=builder /install /usr/local

# Application code copy करा
COPY . .

# Static + media folders बनवा
RUN mkdir -p /app/staticfiles /app/media

# Non-root user बनवा (security best practice)
RUN adduser --disabled-password --gecos "" appuser \
 && chown -R appuser:appuser /app
USER appuser

# Daphne ASGI server port
EXPOSE 8000

# Default command — docker-compose.yml मध्ये override होते
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "core.asgi:application"]
