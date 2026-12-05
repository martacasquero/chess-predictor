"""Tests de la comprobación de compatibilidad del modelo (cargador.py)."""

import pytest

from chess_predictor.cargador import ModeloIncompatible, comprobar_compatible
from chess_predictor.config import NUMERO_DE_JUGADAS
from chess_predictor.features import VARIABLES


def test_modelo_compatible():
    comprobar_compatible({"n": NUMERO_DE_JUGADAS, "columnas": list(VARIABLES)})


def test_modelo_con_otra_n():
    with pytest.raises(ModeloIncompatible, match="n=10"):
        comprobar_compatible({"n": 10, "columnas": list(VARIABLES)})


def test_modelo_v1_sin_variables_de_material():
    columnas_v1 = [v for v in VARIABLES if not v.startswith("material")]
    with pytest.raises(ModeloIncompatible, match="variables"):
        comprobar_compatible({"n": NUMERO_DE_JUGADAS, "columnas": columnas_v1})


def test_el_modelo_versionado_es_compatible():
    """El models/modelo_n20.joblib del repositorio se entrenó con las variables actuales."""
    from chess_predictor.config import RUTA_MODELO
    from chess_predictor.predict import load_model

    if not RUTA_MODELO.exists():
        pytest.skip("Falta el modelo: uv run chess-predictor train --n 20")
    comprobar_compatible(load_model(RUTA_MODELO))
