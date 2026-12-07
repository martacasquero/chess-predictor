from chess_predictor.cargador import cargar_modelo
from chess_predictor.config import VERSION_MODELO
from chess_predictor.llm import generar_explicacion, get_client
from chess_predictor.predict import predict
from chess_predictor.schemas import ExplicacionSalida, PartidaEntrada, PrediccionSalida


def predecir(entrada: PartidaEntrada, bundle: dict | None = None) -> PrediccionSalida:
    partida = entrada.moves
    if bundle is None:
        bundle = cargar_modelo()
    prediccion = predict(bundle, [partida])

    return PrediccionSalida(
        ganador=prediccion.iloc[0, 2],
        prob_blancas=prediccion.iloc[0, 1],
        n=bundle["n"],
        version=VERSION_MODELO,
    )


def explicar(entrada: PartidaEntrada, bundle: dict | None = None) -> ExplicacionSalida:
    """Predice y pide a la IA que explique la predicción. Si la IA falla, lanza ErrorIA."""
    prediccion = predecir(entrada, bundle)
    primeras = " ".join(
        entrada.moves.split()[: prediccion.n]
    )  # Se queda con las NUMERO_DE_JUGADAS primeras jugadas
    llamada_cliente = get_client()
    explicacion = generar_explicacion(
        llamada_cliente, primeras, prediccion.n, prediccion.prob_blancas
    )
    return ExplicacionSalida(explicacion=explicacion, proveedor=llamada_cliente.nombre)
