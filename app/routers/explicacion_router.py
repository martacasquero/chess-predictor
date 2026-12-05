from fastapi import APIRouter, Depends

from app.dependencies import ModeloDep
from app.security import verificar_api_key
from chess_predictor.inference import explicar
from chess_predictor.schemas import ExplicacionSalida, PartidaEntrada

router = APIRouter(tags=["ia generativa"],dependencies=[Depends(verificar_api_key)])

@router.post("/explicar", 
            
            responses={
    401: {"description": "API key incorrecta o ausente"},
    503: {"description": "Modelo no disponible"}
})
def explicar_check(entrada: PartidaEntrada, bundle:ModeloDep) -> ExplicacionSalida: 
    """Endpoint que predice el ganador y pide a la IA generativa que lo explique 

        hay cuatro posibles respuestas: 

        1. 200 Todo ok 
        2. 422 La partida tiene menos de 20 jugadas, vuelve a repetir el post
        3. 401 La API_KEY falta
        4. 503 El modelo no está disponible 

    """
    return explicar(entrada, bundle)

    