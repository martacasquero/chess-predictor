from chess_predictor.llm import (
    MockClient,
    OllamaClient,
    build_prompt,
    explain,
    get_client,
)


def test_build_prompt_incluye_los_datos():
    prompt = build_prompt("e4 e5 Nf3", 3, 0.29)
    assert "e4 e5 Nf3" in prompt
    assert "29%" in prompt


def test_mock_responde_siempre_lo_mismo():
    assert MockClient().generate("cualquier cosa").startswith("[MOCK]")


def test_get_client_por_defecto_es_mock(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert isinstance(get_client(), MockClient)


def test_get_client_proveedor_desconocido_usa_mock(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "patata")
    assert isinstance(get_client(), MockClient)


def test_get_client_huggingface_sin_token_usa_mock(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "huggingface")
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert isinstance(get_client(), MockClient)


def test_get_client_ollama(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    assert isinstance(get_client(), OllamaClient)


class ClienteRoto:
    """Cliente falso que siempre falla, como si Ollama estuviera apagado."""

    def generate(self, prompt):
        raise ConnectionError("Ollama apagado")


def test_explain_no_rompe_si_la_ia_falla():
    texto = explain(ClienteRoto(), "e4 e5", 2, 0.5)
    assert texto == "No se ha podido generar la explicación."


# --- Contrato, timeout y reintentos ------------------------------------------------


def test_todos_los_clientes_cumplen_el_contrato():
    from chess_predictor.llm import ClienteIA, HuggingFaceClient

    clientes = [
        MockClient(),
        OllamaClient("http://x", "m"),
        HuggingFaceClient("token", "m"),
    ]
    for cliente in clientes:
        assert isinstance(cliente, ClienteIA)
        assert isinstance(cliente.nombre, str)


def test_un_objeto_sin_generate_no_cumple_el_contrato():
    from chess_predictor.llm import ClienteIA

    assert not isinstance(object(), ClienteIA)


def test_huggingface_tiene_timeout():
    from chess_predictor.llm import TIMEOUT_SEGUNDOS, HuggingFaceClient

    assert HuggingFaceClient("token", "m").client.timeout == TIMEOUT_SEGUNDOS


def test_ollama_envia_el_timeout(monkeypatch):
    import requests

    from chess_predictor.llm import TIMEOUT_SEGUNDOS

    recibido = {}

    class RespuestaFalsa:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": "hola"}}

    def post_falso(url, json, timeout):
        recibido["timeout"] = timeout
        return RespuestaFalsa()

    monkeypatch.setattr(requests, "post", post_falso)
    assert OllamaClient("http://x", "m").generate("prompt") == "hola"
    assert recibido["timeout"] == TIMEOUT_SEGUNDOS


class ClienteQueFallaUnaVez:
    """Falla en la primera llamada y funciona en la segunda."""

    nombre = "inestable"

    def __init__(self):
        self.llamadas = 0

    def generate(self, prompt):
        self.llamadas += 1
        if self.llamadas == 1:
            raise TimeoutError("primera vez lenta")
        return "explicación"


def test_explain_reintenta_y_acaba_funcionando():
    cliente = ClienteQueFallaUnaVez()
    assert explain(cliente, "e4 e5", 2, 0.5) == "explicación"
    assert cliente.llamadas == 2


class ClienteQueCuenta(ClienteRoto):
    def __init__(self):
        self.llamadas = 0

    def generate(self, prompt):
        self.llamadas += 1
        return super().generate(prompt)


def test_explain_se_rinde_tras_los_reintentos():
    cliente = ClienteQueCuenta()
    assert (
        explain(cliente, "e4 e5", 2, 0.5, reintentos=2)
        == "No se ha podido generar la explicación."
    )
    assert cliente.llamadas == 3


# --- Error tipado y latencia -------------------------------------------------------------


def test_generar_explicacion_lanza_error_ia_si_todo_falla():
    import pytest

    from chess_predictor.llm import ErrorIA, generar_explicacion

    with pytest.raises(ErrorIA):
        generar_explicacion(ClienteRoto(), "e4 e5", 2, 0.5)


def test_generar_explicacion_registra_la_latencia(caplog):
    import logging

    from chess_predictor.llm import generar_explicacion

    with caplog.at_level(logging.INFO, logger="chess_predictor.llm"):
        generar_explicacion(MockClient(), "e4 e5", 2, 0.5)
    assert any(
        "ia_ok proveedor=mock" in r.getMessage() and "latency_ms=" in r.getMessage()
        for r in caplog.records
    )
