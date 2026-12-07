import os
import time

from fastapi import APIRouter, Response, status

from chess_predictor.cargador import ModeloIncompatible, cargar_modelo
from chess_predictor.config import VERSION_MODELO
from chess_predictor.llm import get_client

router = APIRouter(tags=["salud"])
INICIO = time.time()  # se guarda al arrancar la API


@router.get(
    "/health",
    responses={503: {"description": "Servicio degradado: algún check ha fallado"}},
)
def health_check(response: Response):
    """Estado del servicio (público).

    - **200** con `status: ok` si todos los checks pasan.
    - **503** con `status: degraded` si alguno falla (por ejemplo, el modelo no carga).
      La API sigue viva y responde, pero no puede predecir.
    """
    try:
        cargar_modelo()
        modelo_cargado = True
    except FileNotFoundError, ModeloIncompatible:
        modelo_cargado = False

    cliente = get_client()

    checks = {"api": "ok", "modelo": "ok" if modelo_cargado else "error"}
    sano = all(valor == "ok" for valor in checks.values())
    if not sano:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if sano else "degraded",
        "checks": checks,
        "version_modelo": VERSION_MODELO,
        "proveedor_ia": cliente.nombre,
        # El configurado en LLM_PROVIDER. Si no coincide con el real (por ejemplo,
        # huggingface sin HF_TOKEN → mock), el dashboard lo avisa: no se silencia.
        "proveedor_ia_configurado": os.getenv("LLM_PROVIDER", "mock"),
        "modelo_cargado": modelo_cargado,
        "segundos_encendida": round(time.time() - INICIO),
    }
