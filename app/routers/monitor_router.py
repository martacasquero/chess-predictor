"""GET /metricas y GET /logs: datos de operación para el dashboard (requiere API key)."""

from collections import deque

from fastapi import APIRouter, Depends, Query

from app.monitor import METRICAS, RUTA_LOG
from app.security import verificar_api_key

router = APIRouter(tags=["monitorizacion"], dependencies=[Depends(verificar_api_key)])


@router.get(
    "/metricas", responses={401: {"description": "API key incorrecta o ausente"}}
)
def metricas() -> dict:
    """Peticiones por ruta y código, errores, latencia media y tiempo encendida."""
    return METRICAS.resumen()


@router.get("/logs", responses={401: {"description": "API key incorrecta o ausente"}})
def logs(
    lineas: int = Query(50, ge=1, le=500, description="Cuántas líneas devolver"),
) -> list[str]:
    """Últimas líneas de logs/api.log, de la más antigua a la más reciente."""
    # TODO 1: si RUTA_LOG no existe todavía, devolver []
    if not RUTA_LOG.exists():
        return []
    with open(RUTA_LOG, encoding="utf-8") as archivo:
        ultimas = deque(archivo, maxlen=lineas)

    return [linea.rstrip("\n") for linea in ultimas]
