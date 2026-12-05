import time

from fastapi import APIRouter

from chess_predictor.cargador import ModeloIncompatible, cargar_modelo
from chess_predictor.config import VERSION_MODELO
from chess_predictor.llm import get_client

router = APIRouter(tags=["salud"])
INICIO = time.time()          # se guarda al arrancar la API


@router.get("/health")
def health_check():
    """Estado del servicio. Es público y siempre responde 200, aunque el modelo falle."""
    try:
        cargar_modelo()
        modelo_cargado = True
    except (FileNotFoundError, ModeloIncompatible):
        modelo_cargado = False

    cliente = get_client()

    return {
        "status": "ok" if modelo_cargado else "degradado",
        "version_modelo" : VERSION_MODELO,
        "modelo_cargado" : modelo_cargado, 
        "proveedor_ia" :  cliente.nombre,
        "segundos_encendida" : round(time.time() - INICIO)
    }