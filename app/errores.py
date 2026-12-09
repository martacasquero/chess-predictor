"""Traducción central de errores a respuestas HTTP.

Todos los errores salen con la misma forma, sin trazas internas:

    {"error": "<mensaje para el usuario>", "code": "<código estable>", "request_id": "<uuid>"}

Taxonomía (tema 4, E2E II):

| Tipo de fallo            | HTTP | code              | Quién falla         |
|--------------------------|------|-------------------|---------------------|
| Entrada inválida         | 422  | invalid_input     | El cliente          |
| Sin API key / incorrecta | 401  | unauthorized      | El cliente          |
| La IA ha fallado         | 502  | upstream_error    | Servicio externo    |
| Modelo no disponible     | 503  | model_unavailable | Este servicio       |
| La IA no responde a tiempo | 504 | upstream_timeout | Servicio externo    |
| Bug propio               | 500  | internal_error    | Este servicio       |

Para la entrada inválida se usa siempre 422 (el código de validación de FastAPI),
y la respuesta conserva el `detail` con el motivo de cada campo.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from chess_predictor.llm import ErrorIA, TimeoutIA

logger = logging.getLogger("chess_predictor.api")

MENSAJE_ENTRADA_INVALIDA = "La petición no cumple el contrato de entrada."
MENSAJE_IA_NO_DISPONIBLE = (
    "La IA no ha podido generar la explicación. Inténtalo más tarde."
)
MENSAJE_IA_TIMEOUT = "La IA ha tardado demasiado en responder. Inténtalo más tarde."
MENSAJE_ERROR_INTERNO = "Error interno del servidor."

CODIGOS = {
    401: "unauthorized",
    404: "not_found",
    405: "method_not_allowed",
    422: "invalid_input",
    500: "internal_error",
    502: "upstream_error",
    503: "model_unavailable",
    504: "upstream_timeout",
}


def respuesta_error(
    request: Request,
    status_code: int,
    mensaje: str,
    extra: dict | None = None,
    headers: dict | None = None,
) -> JSONResponse:
    contenido = {
        "error": mensaje,
        "code": CODIGOS.get(status_code, "error"),
        "request_id": getattr(request.state, "request_id", "-"),
    }
    contenido.update(extra or {})
    return JSONResponse(status_code=status_code, content=contenido, headers=headers)


async def error_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """401, 404, 405, 503...: los HTTPException que lanzan la seguridad y las dependencias."""
    return respuesta_error(
        request, exc.status_code, str(exc.detail), headers=getattr(exc, "headers", None)
    )


async def error_validacion(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """422: la entrada no cumple el esquema Pydantic. `detail` dice qué campo y por qué."""
    return respuesta_error(
        request,
        422,
        MENSAJE_ENTRADA_INVALIDA,
        extra={"detail": jsonable_encoder(exc.errors())},
    )


async def error_ia(request: Request, exc: ErrorIA) -> JSONResponse:
    """502 si la IA falla; 504 si no responde a tiempo."""
    if isinstance(exc, TimeoutIA):
        return respuesta_error(request, 504, MENSAJE_IA_TIMEOUT)
    return respuesta_error(request, 502, MENSAJE_IA_NO_DISPONIBLE)


async def error_inesperado(request: Request, exc: Exception) -> JSONResponse:
    """500: un fallo no previsto. La traza va al log (con el request_id), nunca al cliente."""
    logger.exception(
        "error_interno request_id=%s", getattr(request.state, "request_id", "-")
    )
    return respuesta_error(request, 500, MENSAJE_ERROR_INTERNO)


def registrar_manejadores(app: FastAPI) -> None:
    """Un único punto donde cada excepción se convierte en su respuesta HTTP."""
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(RequestValidationError, error_validacion)
    app.add_exception_handler(ErrorIA, error_ia)
    app.add_exception_handler(Exception, error_inesperado)
