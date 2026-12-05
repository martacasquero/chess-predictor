from functools import lru_cache

from chess_predictor.config import NUMERO_DE_JUGADAS, RUTA_MODELO
from chess_predictor.predict import load_model


class ModeloIncompatible(ValueError):
    """Se lanza cuando el modelo cargado no es compatible con la configuración actual."""


@lru_cache(maxsize=1)
def cargar_modelo():
    """Carga el modelo desde disco y lo devuelve. Se cachea para no recargarlo en cada petición."""
    bundle = load_model(RUTA_MODELO)
    if bundle["n"] != NUMERO_DE_JUGADAS:
        raise ModeloIncompatible(
            f"El modelo no es compatible. Se requieren {NUMERO_DE_JUGADAS} jugadas, se recibieron {bundle['n']}."
        )
    return bundle
