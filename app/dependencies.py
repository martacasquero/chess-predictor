from typing import Annotated

from fastapi import Depends, HTTPException, status

from chess_predictor.cargador import ModeloIncompatible, cargar_modelo

MENSAJE_MODELO_NO_DISPONIBLE = (
    "Modelo no disponible temporalmente. Intenta de nuevo más tarde."
)


def obtener_modelo():
    """Devuelve el artefacto del modelo o responde 503 si no se puede cargar.

    503 (Service Unavailable) indica que el fallo es del servicio y temporal:
    la peticion era correcta y puede repetirse cuando el modelo este disponible.
    El detalle nunca incluye el texto de la excepcion (puede contener rutas).
    """
    try:
        return cargar_modelo()
    except FileNotFoundError, ModeloIncompatible:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=MENSAJE_MODELO_NO_DISPONIBLE,
        )


ModeloDep = Annotated[dict, Depends(obtener_modelo)]
