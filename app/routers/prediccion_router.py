# endpoint POST /predict  (con API key)
from fastapi import APIRouter, Depends, Request

from app.dependencies import ModeloDep
from app.security import verificar_api_key
from chess_predictor.inference import predecir
from chess_predictor.schemas import PartidaEntrada, PrediccionSalida

router = APIRouter(dependencies=[Depends(verificar_api_key)])


@router.post(
    "/predecir",
    tags=["prediccion de la partida de ajedrez"],
    responses={
        503: {"description": "Modelo no disponible"},
        401: {"description": "API key incorrecta o ausente"},
    },
)
def prediccion(
    entrada: PartidaEntrada, bundle: ModeloDep, request: Request
) -> PrediccionSalida:
    """Endpoint para predecir una partida de ajedrez

    estas son las posibles respuestas:

    1. 200 Todo ok
    2. 422 Entrada incorrecta . La partida debe durar 20 movimientos
    3. 503 El modelo ha fallado
    4.  401 Falta la api key
    """
    salida = predecir(entrada, bundle)
    return salida.model_copy(update={"request_id": request.state.request_id})
