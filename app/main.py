 
"""Punto de entrada de la API.

Arranque, desde la raíz del proyecto:  uv run uvicorn app.main:app --reload
Documentación interactiva:             http://localhost:8000/docs
"""
import logging
import time

from fastapi import FastAPI, Request

from app.monitor import METRICAS, RUTA_LOG
from app.routers import (
    explicacion_router,
    health_router,
    monitor_router,
    prediccion_router,
)

# --- Logging: consola + logs/api.log -------------------------------------------
RUTA_LOG.parent.mkdir(parents=True, exist_ok=True)
logger_paquete = logging.getLogger("chess_predictor")   # padre de todos los loggers del proyecto
logger_paquete.setLevel(logging.INFO)
if not logger_paquete.handlers:                          # evita duplicarlos si se importa dos veces
    formato = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    for handler in (logging.StreamHandler(), logging.FileHandler(RUTA_LOG, encoding="utf-8")):
        handler.setFormatter(formato)
        logger_paquete.addHandler(handler)
logger = logging.getLogger("chess_predictor.api")

# --- La aplicación ---------------------------------------------------------------
app = FastAPI(
    title="Chess Predictor API",
    description="Predice el ganador de una partida de ajedrez a partir de las primeras jugadas",
    version="1.0.0",
)


@app.middleware("http")
async def medir_peticiones(request: Request, call_next):
    """Se ejecuta en TODAS las peticiones: mide cuánto tardan y las apunta."""
    inicio = time.perf_counter()
    try:
        respuesta = await call_next(request)        # aquí se ejecuta el endpoint
        codigo = respuesta.status_code
    except Exception:
        codigo = 500                                # un fallo no controlado también cuenta
        raise
    finally:
        ms = (time.perf_counter() - inicio) * 1000
        METRICAS.registrar(request.url.path, codigo, ms)
        logger.info("%s %s -> %d (%.1f ms)", request.method, request.url.path, codigo, ms)
    return respuesta


app.include_router(health_router.router)
app.include_router(prediccion_router.router)
app.include_router(explicacion_router.router)
app.include_router(monitor_router.router)