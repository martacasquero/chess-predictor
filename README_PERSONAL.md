# README personal: Chess Predictor ♟️

Resumen explicado de los README del proyecto:

- `README.md` (raíz): el README principal.
- `src/chess_predictor/README.md`: estaba en el repo pero **se ha borrado** en local (git lo marca como `D`). Era una versión anterior y más corta del README principal, sin la parte de IA ni de uso.
- `.pytest_cache/README.md`: lo genera pytest automáticamente. Solo dice que esa carpeta es caché y no debe subirse al repo. No tiene que ver con el proyecto.

---

## 1. ¿Qué hace el proyecto?

Predice **quién va a ganar una partida de ajedrez (blancas o negras)** mirando solo las **N primeras medias jugadas**. Después, una IA generativa explica la predicción en lenguaje natural, como haría un comentarista.

Flujo general:

```text
datos de Lichess → modelo de sklearn → predicción → explicación con IA
```

## 2. El problema

- Es una **clasificación binaria**.
- El objetivo (`target`) sale de la columna `winner`: `1` = ganan blancas, `0` = ganan negras.
- Las **tablas se eliminan**: son unas 950 de 20.058 partidas (~5 %), y quitándolas la pregunta queda limpia: "¿quién gana?".
- En el dataset hay 10.001 victorias de blancas y 9.107 de negras, así que las blancas ganan un poco más.

## 3. Los datos

- Fichero: `data/raw/games.csv` (20.058 partidas, 16 columnas, de Lichess.org).
- La licencia **todavía no está indicada**.
- Hay **945 duplicados** (mismo `id`), que se quitan.
- No hay vacíos en las columnas importantes.
- `turns` cuenta **medias jugadas**: N = 20 equivale a 10 jugadas de blancas y 10 de negras.

### Columnas que se usan

| Columna | Para qué |
|---|---|
| `moves` | De aquí salen las variables (las N primeras jugadas). |
| `winner` | De aquí sale el objetivo. |
| `turns` | **Solo como filtro**: se usan las partidas que siguen en juego en la jugada N (`turns > N`). |
| `id` | Para quitar duplicados. |

### Columnas que NO se usan y por qué

- `victory_status`, `last_move_at` y `turns` como variable: son **data leakage** (solo se saben cuando la partida ya ha terminado).
- Ratings, `rated` e `increment_code`: no son trampa, pero la idea es medir cuánto dicen **las jugadas solas**. Con el rating, el modelo se fijaría sobre todo en quién juega mejor.
- `white_id` y `black_id`: el modelo memorizaría jugadores y no funcionaría con jugadores nuevos.
- Columnas de apertura: esa información ya está en `moves`.
- `created_at`: la fecha no aporta nada.

## 4. El pipeline, paso a paso

```text
games.csv → carga → validación → limpieza → variables → entrenamiento → evaluación → modelo .joblib
partida nueva → modelo .joblib → predicción → explicación con IA
```

1. **Carga y validación**: `load_raw` lee el CSV y avisa si no existe. `validate` comprueba que están las columnas necesarias y que `winner` solo vale `white`, `black` o `draw`.
   - ⚠️ El README dice que esto está en `data.py`, pero el fichero real se llama **`load_data.py`**.
2. **Limpieza** (`clean`): quita duplicados y tablas, filtra por `turns > n` y crea `target`. Partidas que quedan: 17.628 (N=10), 16.619 (N=20) y 14.985 (N=30).
3. **Variables** (`features.py`): separa las jugadas de blancas y de negras y cuenta en cada bando:
   - `capturas` (contiene `x`), `jaques` (contiene `+`), `enroque` (empieza por `O-O`, vale 0 o 1), `dama` (empieza por `Q`) y `peones` (empieza por minúscula).
   - Cada una tiene versión `_blancas`, `_negras` y `_diff`, así que salen **15 variables**.
   - Limitación: todas las capturas valen lo mismo (comerse una dama cuenta igual que comerse un peón).
4. **Entrenamiento y evaluación** (`train.py`):
   - Divide 80 % entrenamiento / 20 % test, estratificado y con `random_state=42` para que siempre salga lo mismo.
   - Entrena un **modelo de referencia** (`DummyClassifier`), que siempre dice "ganan blancas".
   - Entrena el modelo real: **`StandardScaler` + `LogisticRegression`**.
   - Guarda el modelo en `models/modelo_n{N}.joblib` (junto con N y los nombres de las columnas) y las métricas en `reports/metricas_n{N}.json`.
   - Se eligió regresión logística porque es rápida e interpretable, y frente a un Random Forest sacó resultados iguales o algo mejores.
5. **Predicción** (`predict.py`): carga el modelo y calcula las variables **con la misma función que en el entrenamiento**. Devuelve la probabilidad de que ganen blancas y el ganador (blancas si la probabilidad es ≥ 0,5). N se lee del modelo guardado, así que no puedes equivocarte de N. Si la partida tiene menos de N jugadas, da un error claro.
6. **Explicación con IA** (`llm.py`): manda a la IA las jugadas y la probabilidad, y le pide 3 frases explicando la predicción. Hay tres "clientes" que funcionan igual (`generate(prompt)`):
   - **Mock** (por defecto): devuelve siempre un texto fijo. No se conecta a nada.
   - **Ollama**: IA gratis en tu Mac (`ollama pull llama3.2:3b`). Es la que se usa de verdad.
   - **Hugging Face**: está hecho, pero da `402 Payment Required` porque las cuentas gratis ya no traen créditos.
   - Si el proveedor no existe o falta el token, se usa el mock. Si la IA falla, sale *"No se ha podido generar la explicación."*, pero **la predicción se muestra igual**.

## 5. Resultados (N = 20)

- Accuracy del modelo: **0,561**, frente a **0,519** del modelo de referencia.
- F1: 0,626. **Ojo:** el F1 no sirve para comparar aquí, porque el modelo de referencia saca ~0,68 al predecir siempre la clase 1.

| N | Accuracy modelo | Accuracy referencia |
|---|---|---|
| 10 | 0,538 | 0,522 |
| 20 | 0,561 | 0,519 |
| 30 | 0,616 | 0,517 |
| 40 | 0,677 | 0,513 |

**Conclusión:** cuantas más jugadas ve el modelo, mejor acierta. Pero subir N hace la pregunta más fácil (la partida ya está más decidida) y deja menos partidas. Por eso N es un parámetro (20 por defecto) y lo importante es la **curva según N**. Para mejorar sin subir N hay que mejorar las variables.

## 6. Cómo usarlo

```bash
uv sync                        # instalar (o: pip install -r requirements.txt)
cp .env.example .env           # configuración; por defecto la IA va en modo mock
uv run chess-predictor train --n 20
uv run chess-predictor predict --moves "e4 e5 Nf3 ..."
uv run chess-predictor predict --explain --moves "e4 e5 Nf3 ..."
```

- Opciones de `train`: `--n` y `--data`.
- Opciones de `predict`: `--moves` (obligatoria), `--n` y `--explain`.
- El modelo de N=20 ya viene entrenado en el repo. Hay que reentrenar si cambian los datos, las variables, el modelo o el N.
- Variables del `.env`: `LLM_PROVIDER`, `OLLAMA_URL`, `OLLAMA_MODEL`, `HF_TOKEN`, `HF_MODEL`. El `.env` no se sube a git.
- Todo queda registrado en `logs/pipeline.log`. Los errores esperables (CSV o modelo que no existe, partida demasiado corta) salen como una línea `ERROR` y el programa termina con código 1.

## 7. Tests

```bash
uv run pytest -v                     # todos (16)
uv run pytest -m "not integration"   # solo unitarios (15)
uv run pytest -m integration         # solo integración (1)
```

- `test_data.py`: carga, validación y limpieza.
- `test_features.py`: variables contadas a mano y un test **anti-leakage** (que solo se usan las N primeras jugadas).
- `test_llm.py`: elección del cliente de IA y que un fallo de la IA no rompe nada. No necesita internet.
- `test_integracion.py`: entrena, guarda, carga y predice con un CSV pequeño de 40 partidas.

## 8. Próximos pasos (Proyecto III)

- Hacer una **API o app** que reutilice `load_model`, `predict`, `explain` y `get_client`.
- **Mejorar el modelo** añadiendo el **material** de cada bando con la librería `chess` y comparar v1 con v2.
- Entrenar un modelo **con rating** para ver cuánto aportan las jugadas por sí solas.
- **CI**: que los tests se ejecuten solos en cada push.
- **Despliegue y monitorización**.

## 9. Uso de IA

Según `AI_USAGE.md`, la IA se usó para optimizar el código y para organizar el README. Las decisiones (estructura, variables, predicción...) son tuyas.
