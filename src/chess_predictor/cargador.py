from functools import lru_cache

from chess_predictor.config import NUMERO_DE_JUGADAS, RUTA_MODELO
from chess_predictor.features import VARIABLES
from chess_predictor.predict import load_model


class ModeloIncompatible(ValueError):
    """Se lanza cuando el modelo cargado no es compatible con la configuración actual."""


def comprobar_compatible(bundle: dict) -> None:
    """Comprueba que el modelo se entrenó con la misma N y las mismas variables que usa el código.

    Así, un modelo antiguo (por ejemplo, el v1 sin variables de material) no se
    sirve por error: la API respondería 503 en lugar de predecir mal.
    """
    if bundle["n"] != NUMERO_DE_JUGADAS:
        raise ModeloIncompatible(
            f"El modelo se entrenó con n={bundle['n']} y la API usa n={NUMERO_DE_JUGADAS}."
        )
    if bundle.get("columnas") != VARIABLES:
        raise ModeloIncompatible(
            "Las variables del modelo no coinciden con las de features.py: vuelve a entrenarlo."
        )


@lru_cache(maxsize=1)
def cargar_modelo():
    """Carga el modelo desde disco y lo devuelve. Se cachea para no recargarlo en cada petición."""
    bundle = load_model(RUTA_MODELO)
    comprobar_compatible(bundle)
    return bundle
