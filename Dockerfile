FROM python:3.12-slim

WORKDIR /app

# Install system dependencies (ffmpeg and curl for health checks)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency spec, readme, and source for package installation
COPY pyproject.toml README.md ./
COPY src/ src/

# Install the application and dependencies
RUN pip install --no-cache-dir .

# Copy remaining configuration and contracts
COPY openapi.yaml .
COPY timeline.schema.json .
COPY .env.example .env

# Expose default port (Render/cloud platforms set $PORT)
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:${PORT:-8000}/health || exit 1

# Start the API server, dynamically binding to $PORT if provided by the host
CMD ["sh", "-c", "uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

