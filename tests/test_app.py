"""Tests de la interfaz Streamlit (frontend/app.py) con AppTest.

La página se ejecuta sin navegador. gateway se sustituye por un TestClient
conectado a la API real en el mismo proceso, así que se prueba el recorrido
completo: interfaz → gateway → API → modelo (falso).
"""

from pathlib import Path

import gateway
import pytest
from conftest import CABECERAS, bundle_falso
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.dependencies import obtener_modelo
from app.main import app as api

RUTA_APP = str(Path(__file__).resolve().parents[1] / "frontend" / "app.py")
FUNCIONES = [
    "consultar_salud",
    "predecir",
    "explicar",
    "obtener_metricas",
    "obtener_logs",
]


@pytest.fixture
def pagina(monkeypatch):
    """La página conectada a la API real (con el modelo falso que da 0.8 a blancas)."""
    api.dependency_overrides[obtener_modelo] = lambda: bundle_falso(0.8)
    cliente = TestClient(api, headers=CABECERAS)
    for nombre in FUNCIONES:
        original = getattr(gateway, nombre)
        monkeypatch.setattr(
            gateway,
            nombre,
            lambda *args, _f=original, **kwargs: _f(*args, cliente=cliente, **kwargs),
        )
    yield AppTest.from_file(RUTA_APP, default_timeout=30).run()
    api.dependency_overrides.clear()


def textos(elementos):
    return " ".join(str(e.value) for e in elementos)


def test_la_pagina_carga_sin_errores(pagina):
    assert not pagina.exception
    assert "API <b>ok</b>" in textos(pagina.sidebar.markdown)


def test_predecir_muestra_el_ganador(pagina):
    pagina.button(key="boton_predecir").click().run()
    assert not pagina.exception
    assert [m.value for m in pagina.metric][:2] == ["80%", "20%"]
    assert "Blancas" in textos(pagina.markdown)


def test_explicar_muestra_el_texto_de_la_ia(pagina):
    pagina.button(key="boton_predecir").click().run()
    pagina.button(key="boton_explicar").click().run()
    assert not pagina.exception
    assert "[MOCK]" in textos(pagina.markdown)


def test_partida_corta_muestra_el_error_de_la_api(pagina):
    pagina.selectbox(key="ejemplo").set_value("Escribir la mía").run()
    pagina.text_area(key="moves_Escribir la mía").input("e4 e5 Nf3").run()
    pagina.button(key="boton_predecir").click().run()
    assert [e.value for e in pagina.error] == [
        "Jugadas: se requieren al menos 20 jugadas, se recibieron 3"
    ]


def test_api_apagada_no_rompe_la_pagina(monkeypatch):
    monkeypatch.setenv("API_URL", "http://127.0.0.1:9")  # puerto donde no hay nada
    pagina = AppTest.from_file(RUTA_APP, default_timeout=30).run()
    assert not pagina.exception
    assert gateway.MENSAJE_API_NO_DISPONIBLE in textos(pagina.error)
