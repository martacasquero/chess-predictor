"""Puente entre el frontend y la API REST de Chess Predictor.

app.py no sabe nada de HTTP: llama a estas funciones y recibe una Respuesta.
Toda la comunicación con la API vive aquí: la URL, la API key, los timeouts y
la traducción de cada código de estado a un mensaje para el usuario.

Configuración (variables de entorno o fichero .env):
    API_URL   URL base de la API (por defecto http://localhost:8000)
    API_KEY   clave que se envía en la cabecera X-API-Key
"""

import os
import time
from dataclasses import dataclass, field
from typing import Any

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from chess_predictor.schemas import ExplicacionSalida, PrediccionSalida

load_dotenv()

URL_POR_DEFECTO = "http://localhost:8000"
TIMEOUT_SEGUNDOS = 10.0
TIMEOUT_IA_SEGUNDOS = 150.0  # la API puede reintentar la IA (2 intentos de hasta 60 s)

# Nombres que ve el usuario para cada campo que puede fallar en un 422
ETIQUETAS = {"moves": "Jugadas", "lineas": "Líneas de log"}

MENSAJE_API_NO_DISPONIBLE = "No se puede conectar con la API. ¿Está arrancada?"
MENSAJE_NO_AUTORIZADO = "El frontend no está autorizado a usar la API. Revisa que API_KEY sea la misma en los dos."
MENSAJE_MODELO_NO_DISPONIBLE = (
    "El modelo no está disponible en este momento. Inténtalo más tarde."
)
MENSAJE_ERROR_INESPERADO = "Ha ocurrido un error inesperado. Inténtalo más tarde."
MENSAJE_IA_NO_DISPONIBLE = (
    "La IA no ha podido generar la explicación. La predicción sigue siendo válida;"
    " inténtalo más tarde."
)
MENSAJE_URL_NO_VALIDA = (
    "La URL de la API (API_URL) no es válida. Revisa la configuración."
)


@dataclass
class Respuesta:
    """Lo que recibe app.py: o unos datos, o una lista de mensajes para el usuario."""

    ok: bool
    datos: Any = None
    errores: list[str] = field(default_factory=list)


def url_api() -> str:
    """URL base de la API. Se lee en cada llamada para que los tests puedan cambiarla.

    Se quitan los espacios y saltos de línea de los extremos: al pegar la URL en un
    panel de configuración es fácil que se cuele un salto de línea al final.
    """
    return os.getenv("API_URL", URL_POR_DEFECTO).strip()


def crear_cliente(timeout: float = TIMEOUT_SEGUNDOS) -> httpx.Client:
    """Cliente HTTP con la URL base, la cabecera X-API-Key y un timeout.

    Sin timeout, si la API se quedara colgada, la página esperaría para siempre.
    """
    return httpx.Client(
        base_url=url_api(),
        headers={"X-API-Key": os.getenv("API_KEY", "").strip()},
        timeout=timeout,
    )


def traducir_errores_api(detalle) -> list[str]:
    """Convierte el `detail` de un 422 de FastAPI en frases para el usuario.

    Cada error trae `loc` (dónde está: ["body", "moves"] o ["query", "lineas"])
    y `msg` (qué pasa). Los errores de los validadores llevan delante
    "Value error, ", que se quita.
    """
    if not isinstance(detalle, list):
        return [str(detalle)]
    mensajes = []
    for error in detalle:
        loc = error.get("loc", [])
        campo = str(loc[1]) if len(loc) > 1 else "Petición"
        etiqueta = ETIQUETAS.get(campo, campo)
        mensaje = str(error.get("msg", "")).removeprefix("Value error, ")
        mensajes.append(f"{etiqueta}: {mensaje}")
    return mensajes


def _traducir(
    respuesta: httpx.Response,
    esquema: type[BaseModel] | None,
    codigos_ok: tuple[int, ...] = (200,),
) -> Respuesta:
    """Traduce el código de estado de la API a una Respuesta."""
    codigo = respuesta.status_code

    if codigo in codigos_ok:
        try:
            datos = respuesta.json()
            if esquema is not None:
                datos = esquema.model_validate(datos)
        except ValueError, ValidationError:  # JSON roto o que no cumple el contrato
            return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
        return Respuesta(ok=True, datos=datos)

    if codigo == 422:
        try:
            detalle = respuesta.json()["detail"]
        except ValueError, KeyError, TypeError:
            return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
        return Respuesta(ok=False, errores=traducir_errores_api(detalle))

    if codigo == 401:
        return Respuesta(ok=False, errores=[MENSAJE_NO_AUTORIZADO])
    if codigo in (502, 504):  # la IA ha fallado o no ha respondido a tiempo
        return Respuesta(ok=False, errores=[MENSAJE_IA_NO_DISPONIBLE])
    if codigo == 503:
        return Respuesta(ok=False, errores=[MENSAJE_MODELO_NO_DISPONIBLE])
    return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])


def _llamar(
    metodo: str,
    ruta: str,
    cliente: httpx.Client | None = None,
    esquema: type[BaseModel] | None = None,
    timeout: float = TIMEOUT_SEGUNDOS,
    codigos_ok: tuple[int, ...] = (200,),
    **kwargs,
) -> Respuesta:
    """Hace la petición y la traduce.

    `cliente` permite inyectar otro cliente en los tests (el TestClient de
    FastAPI o un httpx.Client con MockTransport). Si no se pasa, se crea uno
    y se cierra al terminar; si se pasa, no se cierra.
    """
    propio = cliente is None
    if propio:
        try:
            cliente = crear_cliente(timeout)
        except httpx.InvalidURL, ValueError:  # API_URL mal escrita: no romper la página
            return Respuesta(ok=False, errores=[MENSAJE_URL_NO_VALIDA])
    try:
        respuesta = cliente.request(metodo, ruta, **kwargs)
    except httpx.RequestError:  # API apagada, URL mal, timeout...
        return Respuesta(ok=False, errores=[MENSAJE_API_NO_DISPONIBLE])
    finally:
        if propio:
            cliente.close()
    return _traducir(respuesta, esquema, codigos_ok)


# --- Una función por endpoint ------------------------------------------------------


def consultar_salud(cliente: httpx.Client | None = None) -> Respuesta:
    """GET /health → dict con status, checks, proveedor_ia...

    Un 503 de /health no es un error de conexión: la API responde, pero está
    degradada (por ejemplo, sin modelo). Se devuelven sus datos igualmente.
    """
    return _llamar("GET", "/health", cliente, codigos_ok=(200, 503))


def esperar_api(
    max_segundos: float | None = None,
    pausa: float = 3.0,
    cliente: httpx.Client | None = None,
) -> Respuesta:
    """Llama a /health hasta que la API responda o pasen `max_segundos`.

    En el plan gratuito de Render, la API se duerme tras 15 minutos sin uso y
    tarda alrededor de un minuto en despertar. Sin esta espera, la primera
    visita al dashboard mostraría "No se puede conectar con la API".
    `max_segundos` sale de API_ESPERA_SEGUNDOS (por defecto, 90).
    """
    if max_segundos is None:
        max_segundos = float(os.getenv("API_ESPERA_SEGUNDOS", "90"))
    limite = time.monotonic() + max_segundos
    while True:
        respuesta = consultar_salud(cliente) if cliente else consultar_salud()
        no_responde = respuesta.errores == [MENSAJE_API_NO_DISPONIBLE]
        if not no_responde or time.monotonic() + pausa > limite:
            return respuesta
        time.sleep(pausa)


def predecir(moves: str, cliente: httpx.Client | None = None) -> Respuesta:
    """POST /predecir → PrediccionSalida."""
    return _llamar(
        "POST", "/predecir", cliente, esquema=PrediccionSalida, json={"moves": moves}
    )


def explicar(moves: str, cliente: httpx.Client | None = None) -> Respuesta:
    """POST /explicar → ExplicacionSalida. Con más timeout: la IA puede tardar."""
    return _llamar(
        "POST",
        "/explicar",
        cliente,
        esquema=ExplicacionSalida,
        timeout=TIMEOUT_IA_SEGUNDOS,
        json={"moves": moves},
    )


def obtener_metricas(cliente: httpx.Client | None = None) -> Respuesta:
    """GET /metricas → dict con peticiones, errores, latencia..."""
    return _llamar("GET", "/metricas", cliente)


def obtener_logs(lineas: int = 50, cliente: httpx.Client | None = None) -> Respuesta:
    """GET /logs?lineas=N → lista con las últimas líneas del log de la API."""
    return _llamar("GET", "/logs", cliente, params={"lineas": lineas})
