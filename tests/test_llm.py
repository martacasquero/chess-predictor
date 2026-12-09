import pytest

from chess_predictor.llm import (
    ErrorIA,
    MockClient,
    OllamaClient,
    build_prompt,
    explain,
    generar_explicacion,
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


# --- Qué se reintenta y qué no -----------------------------------------------------------


class ErrorHTTP(Exception):
    """Error con un código HTTP, con la misma forma que los de requests, httpx o huggingface_hub."""

    def __init__(self, codigo):
        super().__init__(f"HTTP {codigo}")
        self.response = type("Respuesta", (), {"status_code": codigo})()


class ClienteQueFallaCon:
    nombre = "falso"

    def __init__(self, error, despues=None):
        self.error = error
        self.despues = despues
        self.llamadas = 0

    def generate(self, prompt):
        self.llamadas += 1
        if self.despues is not None and self.llamadas > 1:
            return self.despues
        raise self.error


@pytest.mark.parametrize("codigo", [400, 401, 402, 403, 404])
def test_no_se_reintentan_los_errores_de_configuracion(codigo):
    cliente = ClienteQueFallaCon(ErrorHTTP(codigo))
    with pytest.raises(ErrorIA, match="configuración"):
        generar_explicacion(cliente, "e4 e5", 2, 0.5, reintentos=3)
    assert cliente.llamadas == 1


@pytest.mark.parametrize(
    "error",
    [
        ErrorHTTP(500),
        ErrorHTTP(503),
        ErrorHTTP(429),
        ErrorHTTP(408),
        TimeoutError("lenta"),
        ConnectionError("caída"),
    ],
)
def test_se_reintentan_los_fallos_transitorios(error):
    cliente = ClienteQueFallaCon(error, despues="explicación")
    assert generar_explicacion(cliente, "e4 e5", 2, 0.5, reintentos=1) == "explicación"
    assert cliente.llamadas == 2


def test_un_fallo_transitorio_que_no_se_arregla_agota_los_reintentos():
    cliente = ClienteQueFallaCon(ErrorHTTP(503))
    with pytest.raises(ErrorIA, match="tras 3 intentos"):
        generar_explicacion(cliente, "e4 e5", 2, 0.5, reintentos=2)
    assert cliente.llamadas == 3


@pytest.mark.parametrize("vacia", ["", "   ", None])
def test_una_respuesta_vacia_falla_de_forma_explicita(vacia):
    class ClienteVacio:
        nombre = "vacio"

        def generate(self, prompt):
            return vacia

    with pytest.raises(ErrorIA, match="vacía"):
        generar_explicacion(ClienteVacio(), "e4 e5", 2, 0.5)


def test_errores_reales_de_requests_se_clasifican_bien():
    import requests

    from chess_predictor.llm import es_transitorio

    def error_requests(codigo):
        respuesta = requests.Response()
        respuesta.status_code = codigo
        return requests.HTTPError(response=respuesta)

    assert not es_transitorio(error_requests(401))
    assert es_transitorio(error_requests(502))
    assert es_transitorio(requests.ConnectionError("Ollama apagado"))


def test_un_timeout_acaba_en_timeout_ia():
    import requests

    from chess_predictor.llm import TimeoutIA, es_timeout

    assert es_timeout(requests.ReadTimeout())
    assert es_timeout(TimeoutError())
    assert not es_timeout(ConnectionError())
    with pytest.raises(TimeoutIA):
        generar_explicacion(ClienteQueFallaCon(TimeoutError("lenta")), "e4 e5", 2, 0.5)
