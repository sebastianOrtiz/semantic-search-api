# ── Stage 1: dependency builder ──────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build tools needed by some native extensions (e.g. asyncpg, tokenizers)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy only the dependency manifest first to maximise Docker layer cache hits.
COPY pyproject.toml ./

# Install the project and all runtime dependencies into an isolated prefix.
RUN pip install --no-cache-dir --prefix=/install ".[dev]" || \
    pip install --no-cache-dir --prefix=/install .


# ── Stage 2: runtime image ───────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

WORKDIR /app

# Create a non-root user for security
RUN groupadd --gid 1001 appgroup && \
    useradd --uid 1001 --gid appgroup --no-create-home appuser

# Copy installed packages from the builder stage
COPY --from=builder /install /usr/local

# Copy application source
COPY src/ ./src/

# The embedding model cache is written to ~/.cache/huggingface inside the
# container.  Mount a volume here in production to persist across restarts.
ENV HF_HOME=/app/.cache/huggingface
RUN mkdir -p /app/.cache/huggingface && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8082

# Run with a single worker — scale horizontally via Docker Compose replicas.
CMD ["python", "-m", "uvicorn", "src.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8082", \
     "--workers", "1"]
