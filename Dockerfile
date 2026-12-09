# Stage 1: Builder
FROM python:3.13-slim AS builder

ENV POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=1 \
    POETRY_VIRTUALENVS_CREATE=1 \
    POETRY_CACHE_DIR=/tmp/poetry_cache

WORKDIR /app

RUN pip install --no-cache-dir poetry

# Copy dependency files and install production packages
COPY pyproject.toml poetry.lock ./
# RUN poetry install --no-root && rm -rf $POETRY_CACHE_DIR
RUN poetry install --no-root --no-ansi \
    && rm -rf $POETRY_CACHE_DIR


# Stage 2: Runtime
FROM python:3.13-slim AS runtime

RUN useradd --create-home appuser
WORKDIR /app

ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

# Copy installed Python dependencies
COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv

# Copy complete application source
COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

# CMD ["fastapi", "run", "main.py", "--port", "8000", "--host", "0.0.0.0"]
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]