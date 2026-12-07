"""Punto de entrada de la API.

Arranque, desde la raíz del proyecto:  uv run uvicorn app.main:app --reload
Documentación interactiva:             http://localhost:8000/docs
"""

import logging
import time
import uuid
from importlib.metadata import version

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.monitor import METRICAS, REQUEST_ID, RUTA_LOG, FiltroRequestId
from app.routers import (
    explicacion_router,
    health_router,
    monitor_router,
    prediccion_router,
)

# --- Logging: consola + logs/api.log -------------------------------------------
RUTA_LOG.parent.mkdir(parents=True, exist_ok=True)
logger_paquete = logging.getLogger(
    "chess_predictor"
)  # padre de todos los loggers del proyecto
logger_paquete.setLevel(logging.INFO)
if not logger_paquete.handlers:  # evita duplicarlos si se importa dos veces
    formato = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(request_id)s | %(message)s"
    )
    for handler in (
        logging.StreamHandler(),
        logging.FileHandler(RUTA_LOG, encoding="utf-8"),
    ):
        handler.setFormatter(formato)
        handler.addFilter(FiltroRequestId())
        logger_paquete.addHandler(handler)
logger = logging.getLogger("chess_predictor.api")

# --- La aplicación ---------------------------------------------------------------
app = FastAPI(
    title="Chess Predictor API",
    description="Predice el ganador de una partida de ajedrez a partir de las primeras jugadas",
    version=version("chess-predictor"),  # la de pyproject.toml: una sola fuente
)


@app.middleware("http")
async def medir_peticiones(request: Request, call_next):
    """Se ejecuta en TODAS las peticiones: les da un request_id, mide cuánto
    tardan y las apunta en las métricas y en el log."""
    request_id = str(uuid.uuid4())
    token = REQUEST_ID.set(request_id)
    request.state.request_id = request_id
    inicio = time.perf_counter()
    try:
        respuesta = await call_next(request)  # aquí se ejecuta el endpoint
        codigo = respuesta.status_code
    except Exception:
        codigo = 500  # un fallo no controlado también cuenta
        raise
    finally:
        ms = (time.perf_counter() - inicio) * 1000
        METRICAS.registrar(request.url.path, codigo, ms)
        logger.info(
            "%s %s -> %d (%.1f ms)", request.method, request.url.path, codigo, ms
        )
        REQUEST_ID.reset(token)
    respuesta.headers["X-Request-ID"] = request_id
    return respuesta


@app.exception_handler(StarletteHTTPException)
async def error_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Errores 401, 404, 502, 503...: {"error": ..., "request_id": ...}, sin trazas."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "request_id": REQUEST_ID.get()},
        headers=getattr(exc, "headers", None),
    )


app.include_router(health_router.router)
app.include_router(prediccion_router.router)
app.include_router(explicacion_router.router)
app.include_router(monitor_router.router)
