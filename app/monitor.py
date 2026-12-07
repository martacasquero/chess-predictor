"""Métricas de la API, guardadas en memoria. Se reinician cada vez que arranca la API."""

import logging
import time
from collections import Counter, deque
from contextvars import ContextVar

from chess_predictor.config import RAIZ

RUTA_LOG = RAIZ / "logs" / "api.log"

# request_id de la petición en curso. El middleware lo fija al empezar cada
# petición, y así cualquier línea de log que se escriba mientras tanto
# (en la API, en la inferencia o en el cliente de IA) lleva el mismo id.
REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="-")


class FiltroRequestId(logging.Filter):
    """Añade el request_id actual a cada línea de log (%(request_id)s)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = REQUEST_ID.get()
        return True


class Metricas:
    """Cuenta las peticiones y mide cuánto tardan."""

    def __init__(self):
        self.inicio = time.time()  # hora de arranque
        self.contador = Counter()  # (ruta, código) -> nº de peticiones
        self.latencias_ms = deque(
            maxlen=1000
        )  # duración de las últimas 1000 peticiones

    def registrar(self, ruta: str, codigo: int, ms: float) -> None:
        """Apunta una petición. La llamará el middleware después de cada una."""
        self.contador[(ruta, codigo)] += 1
        self.latencias_ms.append(ms)

    def resumen(self) -> dict:
        """Lo que devolverá GET /metricas."""
        por_ruta = {}
        for (ruta, codigo), veces in self.contador.items():
            por_ruta.setdefault(ruta, {})[str(codigo)] = veces

        total = sum(self.contador.values())
        errores = sum(
            veces for (_, codigo), veces in self.contador.items() if codigo >= 400
        )
        media = (
            sum(self.latencias_ms) / len(self.latencias_ms)
            if self.latencias_ms
            else 0.0
        )

        return {
            "peticiones_totales": total,
            "errores": errores,
            "por_ruta": por_ruta,
            "latencia_media_ms": round(media, 1),
            "segundos_encendida": round(time.time() - self.inicio),
        }


METRICAS = Metricas()  # una sola instancia para toda la API
