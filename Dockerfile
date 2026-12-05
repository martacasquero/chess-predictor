# Imagen única para los dos servicios: por defecto arranca la API, y
# docker-compose.yml la reutiliza para el dashboard cambiando el comando.
FROM python:3.14-slim

# uv, copiado de su imagen oficial
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# 1) Dependencias. Van en una capa aparte para que Docker las reutilice
#    mientras pyproject.toml y uv.lock no cambien.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

# 2) El código y el modelo entrenado
COPY src ./src
COPY app ./app
COPY frontend ./frontend
COPY models ./models
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app \
    MODEL_PATH=/app/models/modelo_n20.joblib

EXPOSE 8000 8501
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
