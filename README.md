# Chess Predictor ♟️

[![CI](https://github.com/martacasquero/chess-predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/martacasquero/chess-predictor/actions/workflows/ci.yml)

Predicción de **quién ganará una partida de ajedrez (blancas o negras)** a partir de sus **N primeras jugadas**, con una explicación en lenguaje natural generada por IA. El modelo se sirve con una **API FastAPI** y se usa desde un **dashboard web en Streamlit**.

```text
Ingesta → Procesamiento → Modelo sklearn + IA generativa → API (FastAPI) → Dashboard (Streamlit)
```

- **Proyecto II:** datos, pipeline, modelo, inferencia por CLI e IA generativa (mock y real).
- **Proyecto III:** contratos tipados, API con API key, monitorización, dashboard que consume la API y tests de punta a punta.

**Pruébalo:** [dashboard](https://chess-predictor-dashboard.onrender.com) · [API](https://chess-predictor-api.onrender.com/docs) (desplegados en Render; si llevan un rato sin uso, tardan alrededor de un minuto en despertar).

## Inicio rápido

```bash
uv sync                      # instalar dependencias
cp .env.example .env         # configuración: pon tu propia API_KEY (la IA va en modo mock por defecto)
uv run pytest                # ejecutar los tests (139)
```

Arrancar la aplicación (dos terminales, desde la raíz del proyecto):

```bash
uv run uvicorn app.main:app --reload       # terminal 1: la API → http://localhost:8000/docs
uv run streamlit run frontend/app.py       # terminal 2: el dashboard → http://localhost:8501
```

Con Docker, la API y el dashboard a la vez (no hace falta tener uv ni Python):

```bash
cp .env.example .env          # pon tu propia API_KEY
docker compose up --build     # API → http://localhost:8000/docs · dashboard → http://localhost:8501
```

Predicción por línea de comandos, sin API:

```bash
uv run chess-predictor predict --explain --moves "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6 Nc3 Nb4 a3 Nxc2+ Kd1 Nxa1"
```

```text
Ganador previsto: negras (prob. blancas = 0.162)
[MOCK] Aquí aparecería la explicación de la IA.
```

## Arquitectura

```text
                    ┌──────────────────────────── app/ (FastAPI) ─────────────────────────────┐
Streamlit           │  GET  /health     público: estado del servicio                          │
frontend/app.py     │  POST /predecir   ─┐                                                     │
   │                │  POST /explicar   ─┼─ X-API-Key ─▶ src/chess_predictor/inference.py     │
   └─ gateway.py ───┼─ GET  /metricas   ─┤                  ├─ predict.py  → modelo sklearn    │
      (HTTP)        │  GET  /logs       ─┘                  └─ llm.py      → IA generativa     │
                    │  middleware: mide cada petición → métricas + logs/api.log               │
                    └─────────────────────────────────────────────────────────────────────────┘
```

El código está en tres capas, y cada una se puede cambiar sin tocar las demás:

| Capa | Carpeta | Qué sabe |
|---|---|---|
| Web | `app/` | HTTP: rutas, API key, códigos 401/422/503, métricas y logs |
| Contratos e inferencia | `src/chess_predictor/schemas.py`, `inference.py`, `cargador.py` | Traduce entre los esquemas Pydantic y el código del modelo. No depende de FastAPI |
| Modelo (Proyecto II) | `src/chess_predictor/` | Datos, variables, entrenamiento, predicción e IA |

El dashboard **no importa el modelo ni la IA**: todo lo pide a la API por HTTP a través de `frontend/gateway.py`.

## Problema

- **Pregunta:** viendo solo las primeras N jugadas de una partida, ¿quién ganará: blancas o negras?
- **Tipo de problema:** clasificación binaria.
- **Variable objetivo (`target`):** se obtiene de la columna `winner`:
  - `1` → ganan las blancas (`white`)
  - `0` → ganan las negras (`black`)
- **Tablas (`draw`):** se eliminan. Son solo 950 de 20.058 partidas (~5 %) y, al quitarlas, la pregunta queda exactamente como "¿quién gana?".

En el dataset hay 10.001 victorias de blancas y 9.107 de negras.

## Datos

- **Archivo:** `data/raw/games.csv`
- **Tamaño:** 20.058 partidas, 16 columnas.
- **Origen:** [Chess Game Dataset (Lichess)](https://www.kaggle.com/datasets/datasnaek/chess), de Mitchell J (Kaggle). Partidas de [Lichess.org](https://lichess.org) recogidas con la API de Lichess a partir de los miembros de varios equipos de la plataforma.
- **Licencia:** CC0: Public Domain (según la ficha del dataset en Kaggle).
- **Motivación:** comprobar cuánta información sobre el resultado contienen las primeras jugadas de una partida y en qué momento se "decide".

### Características comprobadas

- Hay **945 partidas duplicadas** (mismo `id`) → se eliminan en la limpieza.
- No hay valores vacíos en `id`, `moves`, `winner` ni `turns`.
- `turns` cuenta **medias jugadas** (coincide con el número de movimientos de `moves`). Por tanto, **N = 20 son 10 jugadas de blancas y 10 de negras**.

## Selección de columnas

El CSV se carga completo, pero el pipeline solo **valida** las columnas que necesita:
si un archivo nuevo de partidas no trae alguna columna que no usamos, el pipeline no debe fallar por ello.

### Columnas que se usan

| Columna | Uso |
|---|---|
| `moves` | De aquí se extraen las N primeras jugadas → **variables del modelo**. |
| `winner` | De aquí sale la **variable objetivo** (1 = ganan blancas, 0 = ganan negras). Las filas con `draw` se eliminan. |
| `turns` | **Solo como filtro**: se usan únicamente las partidas que siguen vivas en la jugada N (`turns > N`). Si la partida ya ha terminado antes, el resultado ya se conoce. |
| `id` | Eliminar duplicados e identificar cada partida. |

### Columnas que no se usan y por qué

| Columnas | Motivo |
|---|---|
| `victory_status`, `last_move_at` | **Data leakage:** solo se conocen cuando la partida ha terminado. |
| `turns` (como variable) | **Data leakage:** indica cuánto duró la partida. Solo se usa como filtro. |
| `white_rating`, `black_rating`, `rated`, `increment_code` | No son trampa, pero la pregunta es **solo con las jugadas**. Con el rating, el modelo se apoyaría sobre todo en "quién es mejor jugador" y no se podría medir cuánto aportan las jugadas. |
| `white_id`, `black_id` | El modelo memorizaría jugadores concretos en lugar de aprender de las jugadas, y no serviría con jugadores nuevos. |
| `opening_eco`, `opening_name`, `opening_ply` | Se derivan de las primeras jugadas: esa información ya está en `moves`. |
| `created_at` | La fecha no aporta información sobre el resultado. |

## Pipeline

```text
games.csv → carga → validación → limpieza → variables → entrenamiento → evaluación → modelo .joblib
            └──────── load_data.py ────────┘  features.py  └──────────── train.py ─────────────┘

partida nueva → modelo .joblib → predicción → explicación con IA
                └────── predict.py ──────┘    └─── llm.py ───┘
```

El CLI (`cli.py`) ejecuta el pipeline con un único comando y deja registro en `logs/pipeline.log`.

### 1. Carga y validación (`load_data.py`)

- `load_raw(path)`: lee el CSV; si no existe, lanza `FileNotFoundError` con un mensaje claro.
- `validate(df)`: comprueba que existen las columnas necesarias y que `winner` solo contiene `white`, `black` o `draw`. Si no, lanza `ValueError`.

### 2. Limpieza (`load_data.py`)

`clean(df, n)`:

1. Elimina partidas duplicadas por `id`.
2. Elimina las tablas.
3. Se queda con las partidas que siguen vivas en la jugada N (`turns > n`).
4. Crea la columna `target` (1 = ganan blancas, 0 = ganan negras).

Partidas que quedan según N:

| N | Partidas |
|---|---|
| 10 | 17.628 |
| 20 | 16.619 |
| 30 | 14.985 |

### 3. Variables (`features.py`)

Se toman solo las N primeras jugadas (`moves.split()[:n]`), se separan las de blancas (posiciones pares) y negras (posiciones impares) y se cuentan, para cada bando:

| Variable | Cómo se detecta | Ejemplo |
|---|---|---|
| `capturas` | la jugada contiene `x` | `Bxc6` |
| `jaques` | la jugada contiene `+` | `Qh5+` |
| `enroque` | la jugada empieza por `O-O` (0 o 1) | `O-O`, `O-O-O` |
| `dama` | la jugada empieza por `Q` | `Qf6` |
| `peones` | la jugada empieza por minúscula | `e4`, `dxc6` |
| `material` | se reproduce la partida en un tablero con `python-chess` y se suma el valor de las piezas que quedan: peón 1, caballo 3, alfil 3, torre 5, dama 9 (39 al empezar) | tras `Qxd8+`, las negras pierden 9 |

Para cada una se generan tres columnas: `_blancas`, `_negras` y `_diff` (blancas − negras). En total, **18 variables**. Sus nombres, en orden, están en `features.VARIABLES`.

**Por qué el material (modelo v2).** En el modelo v1, todas las capturas contaban igual: capturar una dama era lo mismo que capturar un peón. El material lo distingue, y es la variable con más peso del modelo v2 (`material_diff`, coeficiente +0,38). Si una jugada del texto no es válida, se cuenta el material de la última posición a la que se ha podido llegar.

### 4. Entrenamiento y evaluación (`train.py`)

`train(data_path, n, model_path, metrics_path)`:

1. Carga, valida, limpia y genera las variables.
2. Separa **80 % entrenamiento / 20 % test** (`stratify=y`, `random_state=42` → resultado reproducible).
3. Entrena un **modelo de referencia** (`DummyClassifier`): predice siempre la clase más frecuente (ganan blancas).
4. Entrena el modelo: **`StandardScaler` + `LogisticRegression`** dentro de un mismo pipeline de sklearn.
5. Calcula accuracy, F1 y accuracy del modelo de referencia.
6. Guarda:
   - el modelo en `models/modelo_n{N}.joblib` (junto con `n` y los nombres de las columnas, para predecir con el mismo N);
   - las métricas en `reports/metricas_n{N}.json`.

**¿Por qué regresión logística?** Es un problema de clasificación binaria, el modelo es rápido e interpretable (sus coeficientes indican qué variables favorecen a blancas o a negras) y, en una comparación con un Random Forest, obtuvo resultados iguales o ligeramente mejores con estas variables.

### 5. Inferencia (`predict.py`)

- `load_model(path)`: carga el `.joblib`; si no existe, avisa de que hay que entrenar antes.
- `predict(bundle, lista_moves)`: calcula las variables con **la misma función que en el entrenamiento** y devuelve, para cada partida, la probabilidad de que ganen las blancas y el ganador previsto (blancas si la probabilidad es ≥ 0,5).
- El N **sale del propio modelo guardado**, así que no se puede usar por error un N distinto al del entrenamiento.
- Si una partida tiene menos de N jugadas, lanza un `ValueError` claro. Si tiene más, solo se usan las N primeras.

### 6. Explicación con IA generativa (`llm.py`)

La IA traduce la predicción a lenguaje natural, como un comentarista: recibe las N primeras jugadas y la probabilidad, y explica en 3 frases por qué el modelo podría pensar eso.

**Contrato tipado.** Todos los clientes cumplen el `Protocol` `ClienteIA`: un atributo `nombre` y un método `generate(prompt: str) -> str`. Son intercambiables, y se puede añadir un proveedor nuevo sin tocar el resto del código.

| Proveedor | `LLM_PROVIDER` | Requisitos |
|---|---|---|
| **Mock** (por defecto) | `mock` | Ninguno. Devuelve un texto fijo; se usa para desarrollar y en los tests. |
| **Ollama** | `ollama` | [Ollama](https://ollama.com) instalado y en marcha, con el modelo descargado (`ollama pull llama3.2:3b`). Gratuito y en local. |
| **Hugging Face** | `huggingface` | `HF_TOKEN` (fine-grained, permiso *Make calls to Inference Providers*) **con créditos**. |

**Robustez:**

- Sin `LLM_PROVIDER`, se usa el mock: por defecto nunca se llama a un servicio externo.
- Si el proveedor es desconocido o falta `HF_TOKEN`, se registra un aviso y se usa el mock. Además, `/health` devuelve el proveedor configurado (`proveedor_ia_configurado`) junto al que se usa de verdad (`proveedor_ia`), y el dashboard avisa si no coinciden: el cambio a mock nunca pasa en silencio.
- **Timeout:** cada llamada a Ollama o a Hugging Face espera como máximo 60 s.
- **Reintentos, solo de lo transitorio:** si la IA da un timeout, un error de conexión, un 5xx o un 429 (demasiadas peticiones), se vuelve a intentar una vez tras una pausa (el doble de larga con 429). Los errores de configuración (401, 402, 403…) **no** se reintentan, porque reintentar no los arregla: falta la clave, los permisos o los créditos.
- **Respuesta vacía:** si la IA responde sin texto, se trata como un fallo explícito, no como una explicación válida.
- Cada intento queda en el log con el proveedor, el código HTTP, si era reintentable y `latency_ms`.
- Si la IA no consigue responder, el CLI muestra *"No se ha podido generar la explicación."* y **la predicción se muestra igualmente**; la API responde **502** en `/explicar` (ver [API](#api-app)), y `/predecir` no se ve afectado.

**Nota sobre Hugging Face:** el cliente está implementado y la llamada llega a la API, pero devuelve `402 Payment Required` porque las cuentas gratuitas ya no incluyen créditos para Inference Providers. Por eso el proveedor real utilizado es **Ollama**.

## API (`app/`)

Arranque y documentación interactiva:

```bash
uv run uvicorn app.main:app --reload
# http://localhost:8000/docs
```

| Método | Ruta | API key | Qué hace | Respuestas |
|---|---|---|---|---|
| `GET` | `/health` | No | Estado del servicio con sus *checks* (`api`, `modelo`), proveedor de IA, versión y tiempo encendida | 200 (`ok`), 503 (`degraded`) |
| `POST` | `/predecir` | Sí | Ganador previsto y probabilidad de que ganen blancas | 200, 401, 422, 503 |
| `POST` | `/explicar` | Sí | Predice y pide a la IA que lo explique | 200, 401, 422, 502, 503, 504 |
| `GET` | `/metricas` | Sí | Peticiones por ruta y código, errores, latencia media | 200, 401 |
| `GET` | `/logs?lineas=50` | Sí | Últimas líneas de `logs/api.log` (de 1 a 500) | 200, 401, 422 |

Ejemplos (cambia `<tu API_KEY>` por la de tu `.env`):

```bash
# 1. Predicción
curl -X POST http://localhost:8000/predecir \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <tu API_KEY>" \
  -d '{"moves": "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6"}'
```

```json
{"ganador": "blancas", "prob_blancas": 0.926, "n": 20, "version": "2.0.0", "request_id": "04559f75-dde1-43a8-83b3-aa08f520c48e"}
```

```bash
# 2. Explicación con IA (con LLM_PROVIDER=mock responde un texto fijo)
curl -X POST http://localhost:8000/explicar \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <tu API_KEY>" \
  -d '{"moves": "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6"}'
```

```json
{"explicacion": "[MOCK] Aquí aparecería la explicación de la IA.", "proveedor": "mock", "request_id": "..."}
```

**Errores.** Todos los errores tienen la misma forma y ninguno devuelve trazas internas. Se traducen en un único sitio, `app/errores.py`, a partir de excepciones propias (`ErrorIA`, `TimeoutIA`) y de las de FastAPI:

```json
{"error": "La IA no ha podido generar la explicación. Inténtalo más tarde.", "code": "upstream_error", "request_id": "3b758c9b-7d87-4771-84c0-9ac588b21164"}
```

| Código | `code` | Cuándo | Quién falla | Nivel en el log |
|---|---|---|---|---|
| 401 | `unauthorized` | Falta la cabecera `X-API-Key` o no coincide | El cliente | WARNING |
| 422 | `invalid_input` | La entrada no cumple el contrato (pocas jugadas, campos extra…). Incluye `detail` con el motivo de cada campo | El cliente | WARNING |
| 500 | `internal_error` | Un fallo no previsto del propio código (la traza va al log, no al cliente) | Este servicio | ERROR |
| 502 | `upstream_error` | La IA ha fallado tras los reintentos | Servicio externo | ERROR |
| 503 | `model_unavailable` | El modelo no se puede cargar | Este servicio | ERROR |
| 504 | `upstream_timeout` | La IA no ha respondido a tiempo | Servicio externo | ERROR |

Para la entrada inválida se usa siempre **422**, el código de validación de FastAPI, en lugar de 400.

**Cómo está construida:**

- **Contratos (`schemas.py`):** `PartidaEntrada` valida que lleguen al menos 20 medias jugadas, normaliza los espacios y rechaza campos extra; `PrediccionSalida` y `ExplicacionSalida` definen la respuesta. Si la entrada no cumple, FastAPI responde **422** con el motivo.
- **API key (`app/security.py`):** cabecera `X-API-Key` comparada en tiempo constante con `API_KEY`. Si falta o no coincide → **401**. Si `API_KEY` no está configurada, se rechaza todo.
- **Modelo como dependencia (`app/dependencies.py`):** `ModeloDep` carga el modelo una sola vez (`lru_cache` en `cargador.py`) y comprueba que su N y sus variables coinciden con las del código (así no se sirve por error un modelo v1). Si no se puede cargar → **503**. En los tests se sustituye por un modelo falso con `dependency_overrides`.
- **`/explicar` solo recibe las jugadas:** la probabilidad la calcula la propia API, para que nadie pueda pedir a la IA que explique una probabilidad inventada.
- **Si la IA falla, `/explicar` responde 502** (Bad Gateway: el fallo es de un servicio externo, no de la petición), **o 504 si no ha respondido a tiempo**. El CLI, en cambio, muestra la predicción con el mensaje *"No se ha podido generar la explicación."*.
- **`request_id`:** cada petición recibe un identificador (UUID) que se devuelve en el JSON y en la cabecera `X-Request-ID`, y que aparece en todas las líneas de log que genera. Con él se puede seguir una petición concreta en `logs/api.log`.

### Monitorización

- **Middleware:** da a cada petición su `request_id`, mide cuánto tarda y la apunta en las métricas (en memoria) y en `logs/api.log`, con el nivel según el resultado: INFO (2xx), WARNING (4xx, error del cliente) o ERROR (5xx).
- **Latencia de la IA:** cada llamada a la IA deja una línea con el proveedor, el intento y `latency_ms`. Una petición a `/explicar` con Ollama apagado se ve así en el log:

  ```text
  20:43:30 | WARNING | chess_predictor.llm | 65f73b09-… | ia_error proveedor=ollama intento=1/2 latency_ms=12.0 error=...
  20:43:31 | WARNING | chess_predictor.llm | 65f73b09-… | ia_error proveedor=ollama intento=2/2 latency_ms=1.6 error=...
  20:43:31 | ERROR   | chess_predictor.llm | 65f73b09-… | ia_fallo proveedor=ollama intentos=2
  20:43:31 | INFO    | chess_predictor.api | 65f73b09-… | POST /explicar -> 502 (1019.9 ms)
  ```

- **`/health`** devuelve un check por componente (`{"api": "ok", "modelo": "ok"}`). Si alguno falla, responde **503** con `status: degraded` y dice cuál, en lugar de un "ok" vacío. Docker Compose y Render lo usan como *healthcheck*. No llama a la IA: solo comprueba qué proveedor está configurado.

  **Por qué 503 y no 200 + `degraded`.** El material de despliegue recomienda responder 200 con `degraded` y reservar el 503 para cuando la instancia no pueda servir de ninguna forma, porque con 503 Render no manda tráfico a la versión nueva. Aquí el único check que puede fallar es el modelo, y sin modelo la API no puede hacer su función (predecir), así que preferimos que Render **no publique** un deploy sin modelo y siga sirviendo el anterior.
- **`/metricas`** y **`/logs`** dan los datos que muestra la pestaña *Operación* del dashboard.

## Dashboard (`frontend/`)

```bash
uv run streamlit run frontend/app.py       # con la API ya arrancada
```

- **🔮 Predecir:** tablero dibujado con `python-chess` y un deslizador para recorrer la partida, barra de probabilidad junto al tablero, ganador previsto y botón para pedir la explicación a la IA. Las jugadas que el modelo no ve (a partir de la 21) aparecen atenuadas.
- **📊 Operación:** estado del servicio (`/health`), métricas, gráfico de peticiones por ruta y código, y logs recientes.
- **⚙️ Cómo funciona:** el problema, la arquitectura y los resultados.

`frontend/gateway.py` es el único punto de contacto con la API: crea el cliente HTTP (URL, `X-API-Key` y timeout) y traduce cada respuesta (200, 401, 422, 503, API apagada o respuesta inesperada) a un mensaje para el usuario. `app.py` solo se ocupa de la presentación.

## Docker

El proyecto se empaqueta en **una sola imagen** (`Dockerfile`) que sirve para los dos servicios; `docker-compose.yml` la arranca dos veces con un comando distinto:

| Servicio | Comando | Puerto | Notas |
|---|---|---|---|
| `api` | `uvicorn app.main:app` | 8000 | Tiene un *healthcheck* que llama a `/health` |
| `frontend` | `streamlit run frontend/app.py` | 8501 | Espera a que la API esté sana y la llama en `http://api:8000` |

```bash
cp .env.example .env          # API_KEY propia; LLM_PROVIDER=mock u ollama
docker compose up --build     # arrancar (Ctrl + C para parar)
docker compose down           # borrar los contenedores
```

Detalles:

- **La imagen:** `python:3.14-slim` + `uv`. Primero se instalan las dependencias (`uv sync --locked --no-dev`, sin pytest ni ruff) en una capa aparte, para que Docker la reutilice mientras no cambien `pyproject.toml` y `uv.lock`; después se copian el código y `models/modelo_n20.joblib`.
- **Qué no entra** (`.dockerignore`): `.env`, `.git`, los datos, los tests, los logs y el entorno virtual. Los secretos llegan al contenedor en tiempo de ejecución con `env_file: .env`, nunca dentro de la imagen.
- **`API_URL`:** dentro de Docker, el dashboard no encuentra la API en `localhost` (cada contenedor tiene el suyo), sino por el nombre del servicio: `http://api:8000`. Compose lo fija y sustituye al valor de `.env`.
- **Ollama:** si `LLM_PROVIDER=ollama`, Ollama sigue corriendo en tu ordenador, fuera de Docker. La API lo encuentra en `http://host.docker.internal:11434`.

## Despliegue en Render

**URL de despliegue:** https://chess-predictor-dashboard.onrender.com

La aplicación está desplegada en [Render](https://render.com) con dos servicios web gratuitos, definidos en `render.yaml` (un *Blueprint*):

| Servicio | URL |
|---|---|
| Dashboard | https://chess-predictor-dashboard.onrender.com |
| API | https://chess-predictor-api.onrender.com/docs |

Los dos usan la misma imagen del `Dockerfile`; el dashboard cambia el comando de arranque. Diferencias con Docker Compose:

- **`API_URL` es la URL pública de la API.** En el plan gratuito, un servicio web no puede recibir tráfico por la red privada de Render, así que el dashboard llama a la API por internet (`https://...onrender.com`), igual que lo haría cualquier cliente.
- **`API_KEY`** la genera Render para la API, y el dashboard la toma de ella (`fromService`). No está escrita en ningún archivo del repositorio.
- **IA en modo mock:** Ollama corre en local, así que en la nube la explicación es la del mock.
- **Arranque en frío:** los servicios gratuitos se duermen tras 15 minutos sin tráfico y tardan alrededor de un minuto en despertar. Al abrirse, el dashboard espera a la API (hasta `API_ESPERA_SEGUNDOS`, 90 por defecto) mostrando "Conectando con la API…", en lugar de dar un error. Aun así, antes de una demo conviene abrir primero la URL de la API (`/health`) y después la del dashboard.
- Cada `git push` a `main` vuelve a desplegar los dos servicios.

## Despliegue paso a paso

### Versiones

| Qué | Versión | Dónde se define | Dónde se ve |
|---|---|---|---|
| Aplicación (API + dashboard) | **1.1.0** | `version` en `pyproject.toml` | `/docs` de la API y los tags de Git (`v1.0.0`, `v1.1.0`) |
| Modelo | **2.0.0** (con material) | `VERSION_MODELO` en `config.py` | Campo `version` de cada predicción y `/health` |

Se versionan por separado porque cambian por motivos distintos: el modelo cambia al reentrenarlo con otras variables; la aplicación, al cambiar la API o el dashboard.

### 1. Build

| Dónde | Cómo |
|---|---|
| Local | `uv sync --locked` (instala exactamente las versiones de `uv.lock`) |
| Docker | `docker compose build` (construye la imagen del `Dockerfile`) |
| Render | Automático en cada push a `main`: construye el `Dockerfile` |

### 2. Variables de entorno

Las de la tabla de [Configuración](#configuración). La única obligatoria es **`API_KEY`**.

- **Local y Docker:** `cp .env.example .env` y edítalo. `.env` no se sube al repositorio.
- **Render:** en cada servicio, pestaña **Environment**. `API_KEY` la genera Render y `API_URL` se pone a mano (sin salto de línea al final).

### 3. Arranque

| Dónde | Cómo |
|---|---|
| Local | `uv run uvicorn app.main:app` y `uv run streamlit run frontend/app.py` |
| Docker | `docker compose up` |
| Render | Automático tras el build; Render espera a que `/health` responda 200 antes de dar el deploy por bueno |

### 4. Smoke test

`scripts/smoke_test.sh` comprueba en segundos que una API arrancada funciona: `/health` con status ok, 401 sin clave, una predicción con `request_id`, 422 con una partida corta y una explicación.

```bash
API_KEY=<tu clave> scripts/smoke_test.sh                                          # local
API_KEY=<clave de Render> scripts/smoke_test.sh https://chess-predictor-api.onrender.com
```

Termina con `OK` o con `FALLO: …` y código de salida 1. La CI lo ejecuta en cada push contra la API arrancada.

### 5. Rollback

- **Render:** en el servicio, página **Deploys** → un deploy anterior que funcionara → **Rollback** → *Rollback to this deploy*. Usa la imagen ya construida, así que es rápido, y desactiva los despliegues automáticos para que un push no vuelva a publicar el cambio roto. En el plan gratuito solo se conservan los dos deploys anteriores; para volver más atrás, **Manual Deploy → Deploy a specific commit** con el commit del tag.
- **Código:** cada versión publicada tiene un tag (`v1.0.0`, `v1.1.0`; ver `RELEASE.md`). Para deshacer un cambio, `git revert <commit>` y push: Render despliega la versión corregida.

### Checklist de cada versión

1. CI en verde (ruff, tests y smoke test).
2. Subir la versión en `pyproject.toml` (y `VERSION_MODELO` si cambia el modelo) y crear el tag: `git tag v1.1.0 && git push --tags`.
3. Push a `main` → Render despliega.
4. Smoke test contra Render.
5. Si algo falla: rollback.

## Resultados

Modelo v2 (con material), N = 20:

```json
{
  "n": 20,
  "partidas_train": 13295,
  "partidas_test": 3324,
  "accuracy": 0.575,
  "f1": 0.639,
  "accuracy_baseline": 0.519
}
```

Comparación del modelo v1 (15 variables, Proyecto II) con el v2 (18 variables, con material), mismo split de test:

| N (medias jugadas) | Baseline | Modelo v1 | Modelo v2 | v2 − v1 |
|---|---|---|---|---|
| 10 | 0,522 | 0,538 | 0,533 | −0,5 pts |
| 20 | 0,519 | 0,561 | **0,575** | +1,4 pts |
| 30 | 0,517 | 0,616 | **0,637** | +2,1 pts |
| 40 | 0,513 | 0,677 | **0,701** | +2,4 pts |

Las métricas de cada N están en `reports/metricas_n{N}.json`.

**Conclusiones:**

- Cuantas más jugadas ve el modelo, mejor predice. Con pocas jugadas la partida apenas está decidida.
- El material **mejora el modelo a partir de N = 20**, y más cuanto mayor es N, porque es cuando ya ha habido intercambios. Con N = 20 el modelo pasa de superar al baseline en 4,2 puntos a superarlo en 5,6.
- Con N = 10 no ayuda (−0,5 puntos, dentro del ruido): en las 10 primeras medias jugadas casi nunca se pierde material.

**Sobre N:** subir N mejora la accuracy, pero hace la pregunta más fácil (la partida ya está más decidida) y deja menos partidas. Por eso N se mantiene como parámetro (por defecto, 20) y el resultado principal es la **curva de accuracy según N**. Para mejorar la accuracy sin subir N, la vía es mejorar las variables, como se ha hecho con el material.

**Sobre las métricas:**

- La métrica de referencia es la **accuracy comparada con el baseline**: el modelo solo aporta valor en la medida en que supera al modelo que predice siempre "ganan blancas".
- El **F1 no es fiable aquí** para comparar con el baseline: el `DummyClassifier` saca un F1 de ~0,68 porque predice siempre la clase 1, lo que infla esa métrica.

## Instalación

El proyecto usa [uv](https://docs.astral.sh/uv/) y Python 3.14.

```bash
uv sync
```

También hay un `requirements.txt` (generado con `uv export --format requirements-txt --no-hashes --no-dev`) para instalar con pip:

```bash
pip install -r requirements.txt
```

## Configuración

```bash
cp .env.example .env
```

| Variable | Por defecto | Descripción |
|---|---|---|
| `API_KEY` | _(vacío)_ | Clave que exige la API en la cabecera `X-API-Key` y que envía el dashboard. **Sin ella, la API rechaza todas las peticiones protegidas.** |
| `API_URL` | `http://localhost:8000` | Dirección de la API que usa el dashboard |
| `API_ESPERA_SEGUNDOS` | `90` | Cuánto espera el dashboard, al abrirse, a que la API despierte (arranque en frío de Render) |
| `MODEL_PATH` | `models/modelo_n20.joblib` | Modelo que sirve la API |
| `LLM_PROVIDER` | `mock` | `mock`, `ollama` o `huggingface` |
| `OLLAMA_URL` | `http://localhost:11434` | Dirección del servidor de Ollama |
| `OLLAMA_MODEL` | `llama3.2:3b` | Modelo de Ollama |
| `HF_TOKEN` | _(vacío)_ | Token de Hugging Face |
| `HF_MODEL` | `meta-llama/Llama-3.1-8B-Instruct` | Modelo de Hugging Face |

El archivo `.env` **no se sube al repositorio** (está en `.gitignore`). Las variables definidas en la terminal tienen prioridad sobre las de `.env`.

## Uso del CLI

```bash
uv run chess-predictor --help
```

### Entrenar

```bash
uv run chess-predictor train --n 20
```

Opciones: `--n` (medias jugadas, por defecto 20) y `--data` (ruta del CSV, por defecto `data/raw/games.csv`).

El repositorio incluye ya entrenado el modelo v2 de N = 20 (`models/modelo_n20.joblib`) y sus métricas, así que se puede predecir sin entrenar. Hay que volver a entrenar cuando:

- se añaden partidas nuevas al CSV;
- cambian las variables (`features.py`);
- cambia el modelo o sus parámetros;
- se quiere usar otro N (cada N es un modelo distinto).

### Predecir

```bash
uv run chess-predictor predict --moves "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6 Nc3 Nb4 a3 Nxc2+ Kd1 Nxa1"
uv run chess-predictor predict --explain --moves "..."     # con explicación de la IA
```

Opciones: `--moves` (jugadas separadas por espacios, obligatorio), `--n` (N del modelo a usar, por defecto 20) y `--explain`.

### Logs y errores

- El CLI registra cada paso en consola y en `logs/pipeline.log`; la API, en `logs/api.log`.
- Los errores esperables (CSV o modelo inexistente, partida demasiado corta) se muestran como una línea de `ERROR` clara y el comando termina con código de salida `1`.

## Tests

```bash
uv run pytest                        # todos (139)
uv run pytest -m "not integration"   # sin el de integración (138)
uv run pytest -m integration         # solo integración (1)
```

No necesitan la API arrancada, ni Ollama, ni token: la IA va siempre en modo mock y la API se prueba en el mismo proceso con `TestClient`.

**Integración continua:** en cada push a `main` y en cada pull request, GitHub Actions (`.github/workflows/ci.yml`) instala el proyecto desde cero con `uv sync --locked`, ejecuta `ruff check`, `ruff format --check` y los tests, y arranca la API para pasarle el smoke test. El resultado se ve en la pestaña *Actions* del repositorio y en la insignia del principio de este README.

| Archivo | Tests | Qué comprueba |
|---|---|---|
| `test_data.py` | 5 | Carga, validación (columnas, `winner`) y limpieza (duplicados, tablas, filtro `turns`, `target`). |
| `test_features.py` | 9 | Variables de una partida contada a mano, **test anti-leakage** (solo se usan las N primeras jugadas) y material: 39 al empezar, una dama vale más que un peón, jugadas no válidas. |
| `test_cargador.py` | 4 | El cargador rechaza un modelo con otra N o sin las variables de material, y el modelo versionado es compatible. |
| `test_llm.py` | 32 | Elección del cliente según `LLM_PROVIDER`, contrato `ClienteIA`, timeouts, qué se reintenta (5xx, 429, timeouts) y qué no (401, 402, 403…), respuesta vacía, errores tipados `ErrorIA` y `TimeoutIA` y `latency_ms` en el log. |
| `test_integracion.py` | 1 | Entrenar → guardar → cargar → predecir, con un CSV pequeño de 40 partidas en una carpeta temporal. |
| `test_api.py` | 41 | `/predecir` y `/explicar`: 200 (con modelo falso y con el real), 401, 422 (pocas jugadas, campos extra, tipos), 502 si falla la IA y 504 si no responde a tiempo (sin trazas), 500 limpio ante un bug propio, 503 (modelo inexistente o incompatible), misma forma `error`/`code`/`request_id` en todos los errores, los errores del cliente como WARNING en el log, `request_id` en el JSON, en la cabecera, en los errores y en los logs, que la API key se comprueba antes que los datos y que `/docs` documenta todos los códigos. |
| `test_monitor.py` | 11 | `/health` (200 `ok` y 503 `degraded`, con sus checks, y aviso si el proveedor de IA no es el configurado), `/metricas`, `/logs` y que el middleware cuenta cada petición con su código. |
| `test_gateway.py` | 31 | Cliente HTTP del dashboard contra la API real y con `MockTransport`: API apagada, timeout, 500, 502 de la IA, `/health` degradado, JSON que no cumple el contrato, `API_URL` con un salto de línea o mal escrita, y espera a que la API despierte. |
| `test_app.py` | 5 | La página de Streamlit con `AppTest`: carga, predice, explica, muestra los errores de la API y no se rompe si la API está apagada. |

Fixtures comunes en `tests/conftest.py`: API key de test, IA en modo mock y un modelo falso con la misma forma que el real.

## Estructura

```text
chess-predictor/
├── app/                          # API FastAPI
│   ├── main.py                   # crea la app, logging, middleware y routers
│   ├── config.py                 # lee .env y API_KEY
│   ├── security.py               # X-API-Key → 401
│   ├── dependencies.py           # ModeloDep → 503 si el modelo no carga
│   ├── monitor.py                # métricas en memoria
│   └── routers/                  # health, prediccion, explicacion y monitor
├── frontend/                     # dashboard Streamlit
│   ├── app.py                    # presentación
│   └── gateway.py                # cliente HTTP de la API
├── src/chess_predictor/
│   ├── config.py                 # rutas, N y versión del modelo
│   ├── schemas.py                # contratos Pydantic
│   ├── cargador.py               # carga el modelo una vez y comprueba su N y sus variables
│   ├── inference.py              # contratos ↔ código del modelo
│   ├── load_data.py              # carga, validación y limpieza
│   ├── features.py               # variables (conteos y material) de las N primeras jugadas
│   ├── train.py                  # entrenamiento, evaluación y guardado
│   ├── predict.py                # carga del modelo e inferencia
│   ├── llm.py                    # clientes de IA generativa (mock, Ollama, Hugging Face)
│   └── cli.py                    # comando chess-predictor (train / predict)
├── tests/                        # 139 tests
├── data/raw/games.csv
├── models/modelo_n20.joblib      # modelo v2 entrenado (N = 20)
├── reports/                      # métricas de cada N (metricas_n10.json … metricas_n40.json)
├── logs/                         # logs del pipeline y de la API (no se suben)
├── .github/workflows/ci.yml      # integración continua (ruff, pytest y smoke test)
├── scripts/smoke_test.sh         # comprobación rápida de una API arrancada
├── Dockerfile                    # imagen de la API y del dashboard
├── docker-compose.yml            # arranca los dos servicios
├── render.yaml                   # despliegue en Render (API + dashboard)
├── .env.example
├── pyproject.toml
├── requirements.txt
├── RELEASE.md                    # versiones, problemas conocidos y guion de la demo
├── AI_USAGE.md
└── README.md
```

## Próximos pasos

- **Comparación con rating:** entrenar un modelo con jugadas + rating para medir cuánto aportan las jugadas por sí mismas.

## Uso de IA en el desarrollo

Ver [AI_USAGE.md](AI_USAGE.md).
