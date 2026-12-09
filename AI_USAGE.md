# Uso de IA en el proyecto

Registro de las aportaciones relevantes de IA en el desarrollo, según la política de la asignatura: una entrada por tarea, con lo que se aceptó, lo que se rechazó y cómo se comprobó. No se citan autocompletados triviales.

**Herramienta:** Claude (claude.ai, Anthropic), en modo asistente con acceso a la carpeta del proyecto para leer el código.
**Modelo:** Claude Opus 5.5.

> La IA generativa que usa la **aplicación** (mock, Ollama con `llama3.2:3b` o Hugging Face) es otra cosa: está descrita en el README, en "Explicación con IA generativa".


- **Proyecto II:** el problema, el dataset, N = 20, las columnas descartadas por data leakage, el baseline, las variables iniciales, el modelo y la organización de carpetas.
- **Proyecto III:** seguir la estructura (`schemas` → `inference` → `app/` → `frontend/gateway.py`); fijar N = 20 en la API; que `/explicar` reciba solo las jugadas y calcule la probabilidad en la API, para que no se pueda explicar una probabilidad inventada; que cada cliente de IA tenga un atributo `nombre` para saber qué proveedor se ha usado de verdad;


`app/config.py` y `app/security.py` están adaptados de la 
 asignatura MLOPS. 

---
 

## Proyecto III

### 2026-12-04 — Contratos e inferencia (`schemas.py`, `config.py`, `cargador.py`, `inference.py`)
- **Objetivo:** pasar de las funciones del Proyecto II a contratos tipados que pueda usar una API.
- **Prompts:**  revisar el código que escribí yo
- **Escrito por mí:** los cuatro ficheros.
- **Sugerencia Aceptada de la ia :** `split()` en lugar de `split(" ")` (espacios dobles); `"examples"` en vez de `"example"`; llamar a mi `predict()` en vez de pasar texto al modelo; leer el modelo una vez con `lru_cache`; `ModeloIncompatible` en el cargador; nombres de salida iguales a los de `predict.py`.
 

### 2026-12-04 — API FastAPI (`app/`)
- **Objetivo:** servir el modelo con `/health`, `/predecir` y `/explicar`, API key, 422 y 503.
- **Escrito por mí:** todo.
- **Aceptado (correcciones de la revisión):** `Annotated[dict, Depends(...)]`, importar `Depends`, `include_router(...router)`, el formato de `responses`, recibir el modelo con `ModeloDep` en vez de como parámetro del cuerpo, quitar tags duplicados.
- **Verificación:** pruebas manuales en `/docs` y con `curl` (200, 401, 422, 503).

### 2026-12-04 — Tests de la API
- **Objetivo:** convertir las pruebas manuales en tests automáticos.
- **Ayuda IA :** `tests/conftest.py` (API key de test, IA mock, modelo falso) y `tests/test_api.py` (`TestClient`, `dependency_overrides`, `monkeypatch`).


### 2026-12-05 — Monitorización (`/health`, `/metricas`, `/logs`)
- **Objetivo:** la línea de Operación del enunciado.
- **Escrito por mí, con guía:** `health_router.py` y `monitor_router.py`.
- **Aceptado:** `status: degradado` en lugar de fallar cuando no hay modelo; `deque` para leer las últimas líneas del log.
- **Corregido:** la primera versión del logging de la IA (`logging.basicConfig`) no escribía el fichero cuando el logging ya estaba configurado; lo detectaron los tests y se cambió por el logger del paquete.


### 2026-12-05 — Dashboard y gateway (`frontend/`)
- **Objetivo:** interfaz que consume la API real (Producto y Operación).
- **ESCRITO POR MI con ayuda de la ia :** `frontend/gateway.py`, `frontend/app.py` (tablero con python-chess, barra de probabilidad, pestaña de Operación), `tests/test_gateway.py` y `tests/test_app.py`.
 

### 2026-12-05 — Feedback del Proyecto II: contrato de la IA, timeout y reintentos
- **Sugerencia IA:** el `Protocol` `ClienteIA`, el timeout de Hugging Face y los reintentos en `llm.py`, con sus tests.


### 2026-12-05 — README del Proyecto III y `requirements.txt`
- **Generado por la IA:** las secciones de arquitectura configuración y tests; corrección `data.py` → `load_data.py`; `requirements.txt` regenerado con `uv export`.
- **Licencia de los datos:** CC0 según la ficha de Kaggle,  
 

### 2026-12-05 — Modelo v2: variables de material
- **Objetivo:** el punto del feedback del II "trabaja las features (material con python-chess)".
- **Verificación:** se reprodujeron primero las métricas del v1 (iguales a las del README) y se compararon con el v2: +1,4 puntos con N = 20; con N = 10 no mejora (−0,5) 
 

### 2026-12-05 — CI, Docker y despliegue en Render
- **Hecho por mí:** Todo, crear el Blueprint en Render y configurar `API_URL`.
- **Corregido:** el dashboard en Render fallaba porque `API_URL` tenía un salto de línea al pegarla; la IA añadió `strip()` y un test (`5455fc0`).
- **Verificación:** CI en verde; `/health` y dashboard en Render.
  

---

## Cómo he revisado lo generado

- Cada cambio se ejecutó con `uv run pytest` antes del commit
- No se ha pegado ningún secreto en los prompts: las claves están en `.env`, que no se sube al repositorio.
