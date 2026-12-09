"""Tests de la API FastAPI: /health, /predecir y /explicar.

Se ejecutan sin arrancar uvicorn: TestClient llama a la API en el mismo proceso.
"""

import pytest
from conftest import CABECERAS, bundle_falso
from fastapi.testclient import TestClient

import app.dependencies
import chess_predictor.inference
from app.dependencies import obtener_modelo
from app.errores import (
    MENSAJE_ERROR_INTERNO,
    MENSAJE_IA_NO_DISPONIBLE,
    MENSAJE_IA_TIMEOUT,
)
from app.main import app as api
from chess_predictor.cargador import ModeloIncompatible
from chess_predictor.config import RUTA_MODELO, VERSION_MODELO

cliente = TestClient(api, headers=CABECERAS)
cliente_sin_clave = TestClient(api)

ENDPOINTS = ["/predecir", "/explicar"]


@pytest.fixture
def modelo_falso():
    """Sustituye la dependencia del modelo por uno falso que siempre da 0.8 a blancas."""
    api.dependency_overrides[obtener_modelo] = lambda: bundle_falso(0.8)
    yield
    api.dependency_overrides.clear()


@pytest.fixture
def modelo_real():
    """Usa el modelo entrenado de verdad; si no existe, el test se salta."""
    if not RUTA_MODELO.exists():
        pytest.skip("Falta el modelo: uv run chess-predictor train --n 20")


# --- GET /health ---------------------------------------------------------------


def test_health():
    """Público y siempre 200. Los detalles de /health están en test_monitor.py."""
    respuesta = cliente_sin_clave.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json()["status"] in ("ok", "degraded")


# --- 401: API key ---------------------------------------------------------------


@pytest.mark.parametrize("ruta", ENDPOINTS)
def test_sin_api_key_da_401(ruta, modelo_falso, partida_ok):
    assert cliente_sin_clave.post(ruta, json=partida_ok).status_code == 401


@pytest.mark.parametrize("ruta", ENDPOINTS)
def test_api_key_incorrecta_da_401(ruta, modelo_falso, partida_ok):
    respuesta = cliente_sin_clave.post(
        ruta, json=partida_ok, headers={"X-API-Key": "otra"}
    )
    assert respuesta.status_code == 401


def test_la_api_key_se_comprueba_antes_que_los_datos(modelo_falso):
    """Sin clave y con datos malos: gana el 401 (la seguridad va primero)."""
    respuesta = cliente_sin_clave.post("/predecir", json={"moves": "e4"})
    assert respuesta.status_code == 401


# --- 200: POST /predecir ---------------------------------------------------------


def test_predecir_con_modelo_falso(modelo_falso, partida_ok):
    respuesta = cliente.post("/predecir", json=partida_ok)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos.pop("request_id") == respuesta.headers["X-Request-ID"]
    assert datos == {
        "ganador": "blancas",
        "prob_blancas": 0.8,
        "n": 20,
        "version": VERSION_MODELO,
    }


def test_predecir_gana_negras_si_prob_menor_que_05(partida_ok):
    api.dependency_overrides[obtener_modelo] = lambda: bundle_falso(0.3)
    try:
        respuesta = cliente.post("/predecir", json=partida_ok)
    finally:
        api.dependency_overrides.clear()
    assert respuesta.status_code == 200
    assert respuesta.json()["ganador"] == "negras"


def test_predecir_con_el_modelo_real(modelo_real, partida_ok):
    respuesta = cliente.post("/predecir", json=partida_ok)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["ganador"] in ("blancas", "negras")
    assert 0 <= datos["prob_blancas"] <= 1
    assert datos["n"] == 20


def test_predecir_acepta_espacios_de_mas(modelo_falso, partida_ok):
    partida_ok["moves"] = "  " + partida_ok["moves"].replace(" ", "   \n") + "  "
    assert cliente.post("/predecir", json=partida_ok).status_code == 200


def test_predecir_solo_admite_post():
    assert cliente.get("/predecir").status_code == 405


# --- 200: POST /explicar ---------------------------------------------------------


def test_explicar_con_mock(modelo_falso, partida_ok):
    respuesta = cliente.post("/explicar", json=partida_ok)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["proveedor"] == "mock"
    assert datos["explicacion"].startswith("[MOCK]")


class ClienteQueFalla:
    """IA que siempre lanza un error, para comprobar que la API no se rompe."""

    nombre = "falla"

    def generate(self, prompt):
        raise ConnectionError("la IA no responde")


def test_explicar_si_la_ia_falla_responde_502(modelo_falso, partida_ok, monkeypatch):
    """Fallo de una dependencia (la IA): 502 con error y request_id, sin trazas."""
    monkeypatch.setattr(chess_predictor.inference, "get_client", ClienteQueFalla)
    respuesta = cliente.post("/explicar", json=partida_ok)
    assert respuesta.status_code == 502
    assert respuesta.json() == {
        "error": MENSAJE_IA_NO_DISPONIBLE,
        "code": "upstream_error",
        "request_id": respuesta.headers["X-Request-ID"],
    }
    assert "Traceback" not in respuesta.text and "ConnectionError" not in respuesta.text


class ClienteLento:
    """IA que nunca responde a tiempo."""

    nombre = "lenta"

    def generate(self, prompt):
        raise TimeoutError("la IA tarda demasiado")


def test_explicar_si_la_ia_no_responde_a_tiempo_responde_504(
    modelo_falso, partida_ok, monkeypatch
):
    monkeypatch.setattr(chess_predictor.inference, "get_client", ClienteLento)
    respuesta = cliente.post("/explicar", json=partida_ok)
    assert respuesta.status_code == 504
    assert respuesta.json()["error"] == MENSAJE_IA_TIMEOUT
    assert respuesta.json()["code"] == "upstream_timeout"


def test_un_bug_propio_da_500_sin_trazas_y_con_request_id(partida_ok, monkeypatch):
    """Error no previsto: 500 limpio al cliente; la traza solo en el log."""
    import app.routers.prediccion_router

    def predecir_roto(entrada, bundle):
        raise RuntimeError("detalle interno que no debe salir")

    api.dependency_overrides[obtener_modelo] = lambda: bundle_falso()
    monkeypatch.setattr(app.routers.prediccion_router, "predecir", predecir_roto)
    try:
        respuesta = TestClient(
            api, headers=CABECERAS, raise_server_exceptions=False
        ).post("/predecir", json=partida_ok)
    finally:
        api.dependency_overrides.clear()
    assert respuesta.status_code == 500
    datos = respuesta.json()
    assert datos["error"] == MENSAJE_ERROR_INTERNO
    assert datos["code"] == "internal_error"
    assert datos["request_id"] not in ("", "-")
    assert "detalle interno" not in respuesta.text and "Traceback" not in respuesta.text


def test_todos_los_errores_tienen_la_misma_forma(partida_ok):
    """401 y 422 también llevan error, code y request_id."""
    sin_clave = cliente_sin_clave.post("/predecir", json=partida_ok).json()
    invalida = cliente.post("/predecir", json={"moves": "e4"}).json()
    assert sin_clave["code"] == "unauthorized" and sin_clave["request_id"]
    assert invalida["code"] == "invalid_input" and invalida["request_id"]
    assert "20" in invalida["detail"][0]["msg"]  # el motivo, campo a campo


def test_los_errores_del_cliente_se_loguean_como_warning(partida_ok):
    request_id = cliente_sin_clave.post("/predecir", json=partida_ok).json()[
        "request_id"
    ]
    lineas = cliente.get("/logs", params={"lineas": 50}).json()
    linea = next(
        linea for linea in lineas if request_id in linea and "/predecir" in linea
    )
    assert "| WARNING |" in linea and "-> 401" in linea


# --- request_id ---------------------------------------------------------------------


@pytest.mark.parametrize("ruta", ENDPOINTS)
def test_request_id_en_cabecera_y_en_el_json(ruta, modelo_falso, partida_ok):
    respuesta = cliente.post(ruta, json=partida_ok)
    assert respuesta.status_code == 200
    assert respuesta.json()["request_id"] == respuesta.headers["X-Request-ID"]


def test_cada_peticion_tiene_su_propio_request_id(modelo_falso, partida_ok):
    ids = {
        cliente.post("/predecir", json=partida_ok).json()["request_id"]
        for _ in range(3)
    }
    assert len(ids) == 3


def test_los_errores_tambien_llevan_request_id(partida_ok):
    respuesta = cliente_sin_clave.post("/predecir", json=partida_ok)
    assert respuesta.status_code == 401
    assert respuesta.json()["request_id"] == respuesta.headers["X-Request-ID"]
    assert "X-Request-ID" in cliente.get("/health").headers


def test_el_request_id_aparece_en_los_logs(modelo_falso, partida_ok):
    request_id = cliente.post("/explicar", json=partida_ok).json()["request_id"]
    lineas = [
        linea
        for linea in cliente.get("/logs", params={"lineas": 50}).json()
        if request_id in linea
    ]
    # la de la IA (con latency_ms) y la del middleware
    assert any(
        "ia_ok proveedor=mock" in linea and "latency_ms=" in linea for linea in lineas
    )
    assert any("POST /explicar -> 200" in linea for linea in lineas)


# --- 422: datos que no cumplen el contrato ------------------------------------------


@pytest.mark.parametrize("ruta", ENDPOINTS)
def test_menos_de_20_jugadas_da_422(ruta, modelo_falso):
    respuesta = cliente.post(ruta, json={"moves": "e4 e5 Nf3"})
    assert respuesta.status_code == 422
    assert "20" in respuesta.json()["detail"][0]["msg"]


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},  # falta moves
        {"moves": ""},  # vacío
        {"moves": "e4 " * 19 + "    "},  # 19 jugadas + espacios
        {"moves": 123},  # no es texto
        {"moves": "e4 " * 20, "campo_extra": 1},  # extra="forbid"
    ],
)
@pytest.mark.parametrize("ruta", ENDPOINTS)
def test_datos_invalidos_dan_422(ruta, cuerpo, modelo_falso):
    assert cliente.post(ruta, json=cuerpo).status_code == 422


def test_sin_cuerpo_da_422(modelo_falso):
    assert cliente.post("/predecir").status_code == 422


# --- 503: modelo no disponible -------------------------------------------------------


@pytest.mark.parametrize(
    "error", [FileNotFoundError("no está"), ModeloIncompatible("n=10")]
)
@pytest.mark.parametrize("ruta", ENDPOINTS)
def test_modelo_no_disponible_da_503(ruta, error, partida_ok, monkeypatch):
    def cargar_que_falla():
        raise error

    monkeypatch.setattr(app.dependencies, "cargar_modelo", cargar_que_falla)
    respuesta = cliente.post(ruta, json=partida_ok)
    assert respuesta.status_code == 503
    assert respuesta.json()["error"] == app.dependencies.MENSAJE_MODELO_NO_DISPONIBLE
    assert respuesta.json()["request_id"] == respuesta.headers["X-Request-ID"]


# --- Documentación OpenAPI -----------------------------------------------------------


def test_openapi_documenta_las_rutas_y_los_errores():
    esquema = cliente.get("/openapi.json").json()
    assert "get" in esquema["paths"]["/health"]
    for ruta in ENDPOINTS:
        respuestas = esquema["paths"][ruta]["post"]["responses"]
        assert {"200", "401", "422", "503"} <= set(respuestas)
    assert "502" in esquema["paths"]["/explicar"]["post"]["responses"]


def test_docs_disponible():
    assert cliente.get("/docs").status_code == 200
