"""Cliente de IA generativa: explica la predicción en lenguaje natural.

Todos los clientes cumplen el mismo contrato (ClienteIA): un `nombre` y un
método `generate(prompt) -> str`. Así son intercambiables y el resto del
código no sabe qué proveedor hay detrás.
"""

import logging
import os
import time
from typing import Protocol, runtime_checkable

logger = logging.getLogger(__name__)

TIMEOUT_SEGUNDOS = 60.0  # máximo que se espera a la IA en cada intento
REINTENTOS = 1  # intentos extra si la llamada falla (2 en total)
ESPERA_SEGUNDOS = 1.0  # pausa antes de reintentar
MENSAJE_SIN_EXPLICACION = "No se ha podido generar la explicación."


@runtime_checkable
class ClienteIA(Protocol):
    """Contrato que cumple cualquier cliente de IA generativa."""

    nombre: str

    def generate(self, prompt: str) -> str:
        """Devuelve el texto generado para `prompt`. Si falla, lanza una excepción."""
        ...


def build_prompt(moves: str, n: int, prob_blancas: float) -> str:
    return (
        "Eres un comentarista de ajedrez. Un modelo ha analizado "
        f"las {n} primeras medias jugadas de esta partida:\n{moves}\n\n"
        f"Probabilidad de que ganen las blancas: {prob_blancas:.0%}\n\n"
        "Explica en 3 frases, en español, por qué el modelo podría pensar eso."
    )


class MockClient:
    """IA de mentira: no se conecta a nada y siempre responde lo mismo."""

    nombre = "mock"

    def generate(self, prompt: str) -> str:
        return "[MOCK] Aquí aparecería la explicación de la IA."


class HuggingFaceClient:
    """IA real: llama a un modelo de lenguaje de Hugging Face (Inference Providers)."""

    nombre = "huggingface"

    def __init__(self, token: str, modelo: str, timeout: float = TIMEOUT_SEGUNDOS):
        from huggingface_hub import InferenceClient

        self.client = InferenceClient(api_key=token, timeout=timeout)
        self.modelo = modelo

    def generate(self, prompt: str) -> str:
        respuesta = self.client.chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model=self.modelo,
            max_tokens=300,
        )
        return respuesta.choices[0].message.content


class OllamaClient:
    """IA real y gratuita: llama a un modelo que corre en local con Ollama.

    Es el proveedor real que se usa, porque Hugging Face pide créditos de pago.
    """

    nombre = "ollama"

    def __init__(self, url: str, modelo: str, timeout: float = TIMEOUT_SEGUNDOS):
        self.url = url
        self.modelo = modelo
        self.timeout = timeout

    def generate(self, prompt: str) -> str:
        import requests

        respuesta = requests.post(
            f"{self.url}/api/chat",
            json={
                "model": self.modelo,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            },
            timeout=self.timeout,
        )
        respuesta.raise_for_status()
        return respuesta.json()["message"]["content"]


def get_client() -> ClienteIA:
    """Elige el cliente según la variable de entorno LLM_PROVIDER."""
    proveedor = os.getenv("LLM_PROVIDER", "mock")

    if proveedor == "mock":
        logger.info("Usando el cliente mock")
        return MockClient()

    if proveedor == "huggingface":
        token = os.getenv("HF_TOKEN")
        if not token:
            logger.warning("Falta HF_TOKEN: se usa el mock")
            return MockClient()
        modelo = os.getenv("HF_MODEL", "meta-llama/Llama-3.1-8B-Instruct")
        logger.info("Usando Hugging Face (%s)", modelo)
        return HuggingFaceClient(token, modelo)

    if proveedor == "ollama":
        url = os.getenv("OLLAMA_URL", "http://localhost:11434")
        modelo = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        logger.info("Usando Ollama (%s)", modelo)
        return OllamaClient(url, modelo)

    logger.warning("Proveedor '%s' desconocido: se usa el mock", proveedor)
    return MockClient()


class ErrorIA(Exception):
    """La IA no ha podido generar la explicación (tras los reintentos)."""


def generar_explicacion(
    client: ClienteIA,
    moves: str,
    n: int,
    prob_blancas: float,
    reintentos: int = REINTENTOS,
    espera: float | None = None,
) -> str:
    """Pide la explicación a la IA, con reintentos. Si todo falla, lanza ErrorIA.

    Cada intento tiene el timeout del cliente. Entre intentos se espera un poco
    más cada vez (espera, 2·espera, ...), por si el fallo era momentáneo.
    Cada llamada deja en el log el proveedor y su latencia (latency_ms).
    """
    espera = ESPERA_SEGUNDOS if espera is None else espera
    prompt = build_prompt(moves, n, prob_blancas)
    intentos = 1 + reintentos
    nombre = getattr(client, "nombre", type(client).__name__)

    for intento in range(1, intentos + 1):
        inicio = time.perf_counter()
        try:
            texto = client.generate(prompt)
        except Exception as e:  # noqa: BLE001 (cualquier fallo del proveedor se reintenta)
            logger.warning(
                "ia_error proveedor=%s intento=%d/%d latency_ms=%.1f error=%s",
                nombre,
                intento,
                intentos,
                _ms_desde(inicio),
                e,
            )
            if intento < intentos:
                time.sleep(espera * intento)
            continue
        logger.info(
            "ia_ok proveedor=%s intento=%d/%d latency_ms=%.1f",
            nombre,
            intento,
            intentos,
            _ms_desde(inicio),
        )
        return texto

    logger.error("ia_fallo proveedor=%s intentos=%d", nombre, intentos)
    raise ErrorIA(f"La IA ({nombre}) no ha respondido tras {intentos} intentos")


def _ms_desde(inicio: float) -> float:
    return (time.perf_counter() - inicio) * 1000


def explain(
    client: ClienteIA,
    moves: str,
    n: int,
    prob_blancas: float,
    reintentos: int = REINTENTOS,
    espera: float | None = None,
) -> str:
    """Como generar_explicacion, pero si la IA falla devuelve un texto en vez de
    lanzar un error. Lo usa el CLI: la predicción se muestra igualmente."""
    try:
        return generar_explicacion(client, moves, n, prob_blancas, reintentos, espera)
    except ErrorIA:
        return MENSAJE_SIN_EXPLICACION
