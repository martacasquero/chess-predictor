"""Tests del cliente HTTP del frontend (frontend/gateway.py).

Sin arrancar uvicorn: a gateway se le pasa
  - el TestClient de FastAPI, que es un httpx.Client conectado a la API real, o
  - un httpx.Client con MockTransport, que simula caídas y respuestas raras.
"""

import gateway
import httpx
import pytest
from conftest import CABECERAS, bundle_falso
from fastapi.testclient import TestClient

from app.dependencies import obtener_modelo
from app.main import app as api
from chess_predictor.schemas import ExplicacionSalida, PrediccionSalida


@pytest.fixture
def cliente_api():
    """TestClient con la API key y el modelo falso (0.8 → blancas)."""
    api.dependency_overrides[obtener_modelo] = lambda: bundle_falso(0.8)
    yield TestClient(api, headers=CABECERAS)
    api.dependency_overrides.clear()


def cliente_falso(manejador) -> httpx.Client:
    """httpx.Client que no sale a la red: cada petición la responde `manejador`."""
    return httpx.Client(
        base_url="http://api-falsa", transport=httpx.MockTransport(manejador)
    )


def responder(codigo, json=None, texto=None):
    def manejador(request):
        if texto is not None:
            return httpx.Response(codigo, text=texto)
        return httpx.Response(codigo, json=json)

    return manejador


# --- Configuración -------------------------------------------------------------------


def test_crear_cliente_usa_la_configuracion(monkeypatch):
    monkeypatch.setenv("API_URL", "http://mi-api:9000")
    monkeypatch.setenv("API_KEY", "secreta")
    with gateway.crear_cliente() as cliente:
        assert str(cliente.base_url).rstrip("/") == "http://mi-api:9000"
        assert cliente.headers["X-API-Key"] == "secreta"
        assert cliente.timeout.read == gateway.TIMEOUT_SEGUNDOS


def test_url_por_defecto(monkeypatch):
    monkeypatch.delenv("API_URL", raising=False)
    assert gateway.url_api() == "http://localhost:8000"


# --- Traducción de errores 422 ------------------------------------------------------------


def test_traducir_error_de_un_campo():
    detalle = [
        {
            "loc": ["body", "moves"],
            "msg": "Value error, se requieren al menos 20 jugadas",
        }
    ]
    assert gateway.traducir_errores_api(detalle) == [
        "Jugadas: se requieren al menos 20 jugadas"
    ]


def test_traducir_error_de_query():
    detalle = [
        {
            "loc": ["query", "lineas"],
            "msg": "Input should be greater than or equal to 1",
        }
    ]
    assert gateway.traducir_errores_api(detalle) == [
        "Líneas de log: Input should be greater than or equal to 1"
    ]


def test_traducir_error_sin_campo():
    assert gateway.traducir_errores_api(
        [{"loc": ["body"], "msg": "Field required"}]
    ) == ["Petición: Field required"]


# --- Contra la API real (TestClient) -------------------------------------------------------


def test_salud(cliente_api):
    respuesta = gateway.consultar_salud(cliente_api)
    assert respuesta.ok
    assert respuesta.datos["status"] in ("ok", "degraded")


def test_predecir_ok(cliente_api, partida_ok):
    respuesta = gateway.predecir(partida_ok["moves"], cliente_api)
    assert respuesta.ok
    assert isinstance(respuesta.datos, PrediccionSalida)
    assert respuesta.datos.ganador == "blancas"
    assert respuesta.datos.prob_blancas == 0.8


def test_predecir_pocas_jugadas_da_mensaje_para_el_usuario(cliente_api):
    respuesta = gateway.predecir("e4 e5 Nf3", cliente_api)
    assert not respuesta.ok
    assert respuesta.errores == [
        "Jugadas: se requieren al menos 20 jugadas, se recibieron 3"
    ]


def test_explicar_ok(cliente_api, partida_ok):
    respuesta = gateway.explicar(partida_ok["moves"], cliente_api)
    assert respuesta.ok
    assert isinstance(respuesta.datos, ExplicacionSalida)
    assert respuesta.datos.proveedor == "mock"


def test_metricas_y_logs(cliente_api):
    metricas = gateway.obtener_metricas(cliente_api)
    assert metricas.ok and "peticiones_totales" in metricas.datos
    logs = gateway.obtener_logs(5, cliente_api)
    assert logs.ok and isinstance(logs.datos, list) and len(logs.datos) <= 5


def test_logs_con_lineas_invalidas(cliente_api):
    respuesta = gateway.obtener_logs(0, cliente_api)
    assert not respuesta.ok
    assert respuesta.errores[0].startswith("Líneas de log:")


def test_sin_api_key_da_mensaje_de_no_autorizado(partida_ok):
    respuesta = gateway.predecir(partida_ok["moves"], TestClient(api))
    assert respuesta.errores == [gateway.MENSAJE_NO_AUTORIZADO]


def test_modelo_no_disponible(partida_ok, monkeypatch):
    import app.dependencies

    def cargar_que_falla():
        raise FileNotFoundError("no está")

    monkeypatch.setattr(app.dependencies, "cargar_modelo", cargar_que_falla)
    respuesta = gateway.predecir(
        partida_ok["moves"], TestClient(api, headers=CABECERAS)
    )
    assert respuesta.errores == [gateway.MENSAJE_MODELO_NO_DISPONIBLE]


# --- Fallos simulados (MockTransport) ---------------------------------------------------------


def test_api_apagada():
    def manejador(request):
        raise httpx.ConnectError("conexión rechazada")

    respuesta = gateway.consultar_salud(cliente_falso(manejador))
    assert respuesta.errores == [gateway.MENSAJE_API_NO_DISPONIBLE]


def test_timeout():
    def manejador(request):
        raise httpx.ReadTimeout("tarda demasiado")

    respuesta = gateway.explicar("e4 " * 20, cliente_falso(manejador))
    assert respuesta.errores == [gateway.MENSAJE_API_NO_DISPONIBLE]


@pytest.mark.parametrize("codigo", [404, 500])
def test_otros_codigos_dan_error_inesperado(codigo):
    respuesta = gateway.predecir(
        "e4 " * 20, cliente_falso(responder(codigo, {"detail": "x"}))
    )
    assert respuesta.errores == [gateway.MENSAJE_ERROR_INESPERADO]


def test_200_que_no_cumple_el_contrato():
    raro = responder(200, {"ganador": "empate", "prob_blancas": 7})
    respuesta = gateway.predecir("e4 " * 20, cliente_falso(raro))
    assert respuesta.errores == [gateway.MENSAJE_ERROR_INESPERADO]


def test_200_que_no_es_json():
    respuesta = gateway.consultar_salud(cliente_falso(responder(200, texto="<html>")))
    assert respuesta.errores == [gateway.MENSAJE_ERROR_INESPERADO]


def test_422_con_formato_raro():
    respuesta = gateway.predecir("e4", cliente_falso(responder(422, {"otra_cosa": 1})))
    assert respuesta.errores == [gateway.MENSAJE_ERROR_INESPERADO]


def test_envia_las_jugadas_como_json():
    recibido = {}

    def manejador(request):
        recibido["ruta"] = request.url.path
        recibido["cuerpo"] = request.content
        return httpx.Response(401)

    gateway.predecir("e4 e5", cliente_falso(manejador))
    assert recibido["ruta"] == "/predecir"
    assert recibido["cuerpo"] == b'{"moves":"e4 e5"}'


def test_no_cierra_el_cliente_que_le_pasan(cliente_api):
    gateway.consultar_salud(cliente_api)
    assert not cliente_api.is_closed


# --- Configuración con errores de pegado ------------------------------------------------


def test_api_url_con_salto_de_linea_al_final(monkeypatch):
    """Al pegar la URL en Render se coló un "\n" al final y la página se rompía."""
    monkeypatch.setenv("API_URL", "https://mi-api.onrender.com\n")
    monkeypatch.setenv("API_KEY", " secreta\n")
    with gateway.crear_cliente() as cliente:
        assert str(cliente.base_url).rstrip("/") == "https://mi-api.onrender.com"
        assert cliente.headers["X-API-Key"] == "secreta"


def test_api_url_invalida_da_mensaje_y_no_rompe(monkeypatch):
    monkeypatch.setenv("API_URL", "http://[::1")  # corchete sin cerrar
    respuesta = gateway.consultar_salud()
    assert respuesta.errores == [gateway.MENSAJE_URL_NO_VALIDA]


# --- Errores nuevos: 502 de la IA y /health degradado ------------------------------------


def test_502_de_la_ia_da_su_propio_mensaje():
    falso = cliente_falso(responder(502, {"error": "x", "request_id": "abc"}))
    respuesta = gateway.explicar("e4 " * 20, falso)
    assert respuesta.errores == [gateway.MENSAJE_IA_NO_DISPONIBLE]


def test_health_degradado_devuelve_los_datos():
    """/health con 503 no es "API caída": la API responde y dice qué falla."""
    cuerpo = {"status": "degraded", "checks": {"api": "ok", "modelo": "error"}}
    respuesta = gateway.consultar_salud(cliente_falso(responder(503, cuerpo)))
    assert respuesta.ok
    assert respuesta.datos["status"] == "degraded"


def test_503_en_predecir_sigue_siendo_modelo_no_disponible():
    respuesta = gateway.predecir(
        "e4 " * 20, cliente_falso(responder(503, {"error": "x"}))
    )
    assert respuesta.errores == [gateway.MENSAJE_MODELO_NO_DISPONIBLE]


# --- Arranque en frío (Render) ------------------------------------------------------------


def test_esperar_api_reintenta_hasta_que_despierta(monkeypatch):
    monkeypatch.setattr(gateway.time, "sleep", lambda segundos: None)
    llamadas = {"n": 0}

    def manejador(request):
        llamadas["n"] += 1
        if llamadas["n"] < 3:
            raise httpx.ConnectError("dormida")
        return httpx.Response(200, json={"status": "ok"})

    respuesta = gateway.esperar_api(
        max_segundos=60, pausa=1, cliente=cliente_falso(manejador)
    )
    assert respuesta.ok
    assert llamadas["n"] == 3


def test_esperar_api_se_rinde_al_pasar_el_limite():
    def manejador(request):
        raise httpx.ConnectError("apagada")

    respuesta = gateway.esperar_api(max_segundos=0, cliente=cliente_falso(manejador))
    assert respuesta.errores == [gateway.MENSAJE_API_NO_DISPONIBLE]


def test_esperar_api_no_espera_si_la_api_responde_con_error():
    """Un 401 no es "dormida": se devuelve enseguida."""
    llamadas = {"n": 0}

    def manejador(request):
        llamadas["n"] += 1
        return httpx.Response(401, json={"error": "x"})

    respuesta = gateway.esperar_api(max_segundos=60, cliente=cliente_falso(manejador))
    assert respuesta.errores == [gateway.MENSAJE_NO_AUTORIZADO]
    assert llamadas["n"] == 1


def test_504_de_la_ia_tambien_da_el_mensaje_de_la_ia():
    respuesta = gateway.explicar(
        "e4 " * 20, cliente_falso(responder(504, {"error": "x"}))
    )
    assert respuesta.errores == [gateway.MENSAJE_IA_NO_DISPONIBLE]
