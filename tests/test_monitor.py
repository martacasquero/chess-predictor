"""Tests de la monitorización: GET /health, GET /metricas, GET /logs y el middleware."""

from conftest import CABECERAS, bundle_falso
from fastapi.testclient import TestClient

import app.routers.health_router
import app.routers.monitor_router
from app.dependencies import obtener_modelo
from app.main import app as api
from chess_predictor.config import VERSION_MODELO

cliente = TestClient(api, headers=CABECERAS)
cliente_sin_clave = TestClient(api)


# --- GET /health ---------------------------------------------------------------------


def test_health_es_publico_y_tiene_todos_los_campos():
    respuesta = cliente_sin_clave.get("/health")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert set(datos) == {
        "status",
        "checks",
        "version_modelo",
        "modelo_cargado",
        "proveedor_ia",
        "proveedor_ia_configurado",
        "segundos_encendida",
    }
    assert datos["version_modelo"] == VERSION_MODELO
    assert datos["proveedor_ia"] == "mock"
    assert datos["segundos_encendida"] >= 0


def test_health_ok_si_el_modelo_carga(monkeypatch):
    monkeypatch.setattr(
        app.routers.health_router, "cargar_modelo", lambda: bundle_falso()
    )
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["status"] == "ok"
    assert datos["checks"] == {"api": "ok", "modelo": "ok"}
    assert datos["modelo_cargado"] is True


def test_health_degradado_si_el_modelo_no_carga(monkeypatch):
    """Sin modelo, /health responde 503 con status "degraded" y dice qué check falla."""

    def cargar_que_falla():
        raise FileNotFoundError("no está")

    monkeypatch.setattr(app.routers.health_router, "cargar_modelo", cargar_que_falla)
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 503
    assert respuesta.json()["status"] == "degraded"
    assert respuesta.json()["checks"] == {"api": "ok", "modelo": "error"}
    assert respuesta.json()["modelo_cargado"] is False


# --- 401 en los endpoints de operación -------------------------------------------------


def test_metricas_y_logs_piden_api_key():
    assert cliente_sin_clave.get("/metricas").status_code == 401
    assert cliente_sin_clave.get("/logs").status_code == 401


# --- GET /metricas y el middleware ----------------------------------------------------


def contar(metricas, ruta, codigo):
    return metricas["por_ruta"].get(ruta, {}).get(str(codigo), 0)


def test_metricas_tiene_la_forma_esperada():
    datos = cliente.get("/metricas").json()
    assert set(datos) == {
        "peticiones_totales",
        "errores",
        "por_ruta",
        "latencia_media_ms",
        "segundos_encendida",
    }


def test_el_middleware_cuenta_cada_peticion_con_su_codigo(partida_ok):
    antes = cliente.get("/metricas").json()

    api.dependency_overrides[obtener_modelo] = lambda: bundle_falso()
    try:
        cliente.post("/predecir", json=partida_ok)  # 200
        cliente.post("/predecir", json={"moves": "e4"})  # 422
        cliente_sin_clave.post("/predecir", json=partida_ok)  # 401
    finally:
        api.dependency_overrides.clear()

    despues = cliente.get("/metricas").json()
    for codigo in (200, 422, 401):
        assert (
            contar(despues, "/predecir", codigo)
            == contar(antes, "/predecir", codigo) + 1
        )
    # las 3 de /predecir + el GET /metricas de "antes"
    assert despues["peticiones_totales"] == antes["peticiones_totales"] + 4
    assert despues["errores"] == antes["errores"] + 2
    assert despues["latencia_media_ms"] >= 0


# --- GET /logs ---------------------------------------------------------------------------


def test_logs_devuelve_las_ultimas_lineas():
    cliente.get("/health")
    respuesta = cliente.get("/logs", params={"lineas": 3})
    assert respuesta.status_code == 200
    lineas = respuesta.json()
    assert 1 <= len(lineas) <= 3
    assert all(isinstance(linea, str) and not linea.endswith("\n") for linea in lineas)


def test_logs_incluye_las_peticiones_recientes():
    cliente.get("/health")
    lineas = cliente.get("/logs", params={"lineas": 20}).json()
    assert any("GET /health -> 200" in linea for linea in lineas)


def test_logs_valida_el_numero_de_lineas():
    assert cliente.get("/logs", params={"lineas": 0}).status_code == 422
    assert cliente.get("/logs", params={"lineas": 501}).status_code == 422


def test_logs_sin_archivo_devuelve_lista_vacia(monkeypatch, tmp_path):
    monkeypatch.setattr(
        app.routers.monitor_router, "RUTA_LOG", tmp_path / "no_existe.log"
    )
    respuesta = cliente.get("/logs")
    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_health_avisa_si_el_proveedor_de_ia_no_es_el_configurado(monkeypatch):
    """LLM_PROVIDER=huggingface sin HF_TOKEN usa el mock: /health lo deja a la vista."""
    monkeypatch.setenv("LLM_PROVIDER", "huggingface")
    monkeypatch.delenv("HF_TOKEN", raising=False)
    datos = cliente.get("/health").json()
    assert datos["proveedor_ia_configurado"] == "huggingface"
    assert datos["proveedor_ia"] == "mock"
