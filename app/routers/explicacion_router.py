from fastapi import APIRouter, Depends, Request

from app.dependencies import ModeloDep
from app.security import verificar_api_key
from chess_predictor.inference import explicar
from chess_predictor.schemas import ExplicacionSalida, PartidaEntrada

router = APIRouter(tags=["ia generativa"], dependencies=[Depends(verificar_api_key)])


@router.post(
    "/explicar",
    responses={
        401: {"description": "API key incorrecta o ausente"},
        502: {"description": "La IA generativa ha fallado (tras los reintentos)"},
        503: {"description": "Modelo no disponible"},
        504: {"description": "La IA no ha respondido a tiempo"},
    },
)
def explicar_check(
    entrada: PartidaEntrada, bundle: ModeloDep, request: Request
) -> ExplicacionSalida:
    """Endpoint que predice el ganador y pide a la IA generativa que lo explique

    hay cuatro posibles respuestas:

    1. 200 Todo ok
    2. 422 La partida tiene menos de 20 jugadas, vuelve a repetir el post
    3. 401 La API_KEY falta
    4. 503 El modelo no está disponible
    5. 502 La IA ha fallado (Bad Gateway: el fallo es de un servicio externo)
    6. 504 La IA no ha respondido a tiempo

    Los errores de la IA (ErrorIA, TimeoutIA) los traduce app/errores.py.

    """
    salida = explicar(entrada, bundle)
    return salida.model_copy(update={"request_id": request.state.request_id})
