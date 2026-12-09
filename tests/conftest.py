"""Fixtures comunes de los tests."""

import numpy as np
import pytest

import chess_predictor.llm
from chess_predictor.config import NUMERO_DE_JUGADAS
from chess_predictor.schemas import EJEMPLO_PARTIDA

# Clave que usan los tests de la API. La fija el fixture entorno_de_test.
CLAVE_TEST = "clave-de-test"
CABECERAS = {"X-API-Key": CLAVE_TEST}


@pytest.fixture(autouse=True)
def entorno_de_test(monkeypatch):
    """Todos los tests usan la misma API key y la IA mock, diga lo que diga tu .env.

    Además, los reintentos de la IA no esperan, para que los tests vayan rápido.
    """
    monkeypatch.setenv("API_KEY", CLAVE_TEST)
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setattr(chess_predictor.llm, "ESPERA_SEGUNDOS", 0)
    monkeypatch.setenv("API_ESPERA_SEGUNDOS", "0")  # el dashboard no espera a la API


@pytest.fixture
def partida_ok():
    """Copia de la partida de ejemplo (20 medias jugadas)."""
    return dict(EJEMPLO_PARTIDA)


class ModeloFalso:
    """Doble de prueba: devuelve siempre la misma probabilidad de que ganen blancas."""

    def __init__(self, prob_blancas):
        self.prob_blancas = prob_blancas

    def predict_proba(self, X):
        # Mismo formato que sklearn: una fila por partida, columnas [negras, blancas]
        return np.array([[1 - self.prob_blancas, self.prob_blancas]] * len(X))


def bundle_falso(prob_blancas=0.8):
    """Bundle con la misma forma que el .joblib real, pero con el modelo falso."""
    return {"model": ModeloFalso(prob_blancas), "n": NUMERO_DE_JUGADAS, "columnas": []}
