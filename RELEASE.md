# Releases — Chess Predictor

| Versión | Fecha | Tag | Modelo |
|---|---|---|---|
| **1.1.0** | 2026-12-09 | `v1.1.0` | 2.0.0 (con material) |
| 1.0.0 | 2026-12-07 | `v1.0.0` | 2.0.0 (con material) |

- **Dashboard:** https://chess-predictor-dashboard.onrender.com
- **API:** https://chess-predictor-api.onrender.com/docs

## v1.1.0

- Errores traducidos en un único sitio (`app/errores.py`), todos con `error`, `code` y `request_id`: 401, 422, 500, 502, 503 y **504 si la IA no responde a tiempo**.
- Log con nivel según el resultado: INFO (2xx), WARNING (4xx), ERROR (5xx).
- La IA solo se reintenta ante fallos transitorios (timeout, conexión, 5xx, 429); los de configuración (401, 402, 403…) no. Una respuesta vacía es un error.
- `/health` muestra el proveedor de IA configurado y el real; el dashboard avisa si no coinciden.
- El dashboard espera a que la API despierte (arranque en frío de Render).
- La CI también comprueba el formato (`ruff format --check`).

## v1.0.0

Primera versión completa del Proyecto III: API FastAPI con API key, `request_id`, `/health` con checks, métricas y logs; dashboard Streamlit que consume la API; modelo v2 con variables de material; CI con tests y smoke test; Docker Compose y despliegue en Render.

## Cómo se verifica una versión

1. CI en verde en GitHub Actions (ruff, tests y smoke test contra la API arrancada).
2. Tag `vX.Y.Z` en el commit verificado.
3. Render despliega y espera a que `/health` responda 200.
4. Smoke test contra la URL pública:

   ```bash
   API_KEY=<clave de Render> scripts/smoke_test.sh https://chess-predictor-api.onrender.com
   ```

5. Si falla: rollback desde la página **Deploys** de Render (ver README, "Despliegue paso a paso").

## Problemas conocidos

| Problema | Efecto | Mitigación |
|---|---|---|
| Plan gratuito de Render: los servicios se duermen tras 15 min sin uso | La primera visita tarda alrededor de un minuto | El dashboard espera hasta 90 s; antes de una demo, abrir primero `/health` |
| En Render la IA va en modo **mock** | La explicación es un texto fijo | Ollama corre en local; para IA real en la nube haría falta un proveedor con créditos (Hugging Face devuelve 402 sin ellos) |
| Métricas en memoria y logs en el disco del contenedor | Se pierden en cada reinicio o deploy | Suficiente para la demo; en producción irían a un servicio de logs |
| Accuracy modesta: 57,5 % con N = 20 (baseline 51,9 %) | El modelo se equivoca a menudo en partidas igualadas | Es el límite de predecir con 20 medias jugadas; la mejora v2 está documentada en el README |
| La API usa siempre N = 20 | No se pueden pedir predicciones con otra N por la API | El CLI sí admite otras N (`--n`) |
| Sin límite de peticiones (*rate limiting*) | Un cliente con la API key podría saturar la IA | Protegido por API key; pendiente si se abriera a más usuarios |
| Jugadas en texto que no son legales | El material se calcula hasta la última jugada válida | El tablero del dashboard avisa de la jugada no válida |

## Guion de la demo (5–7 minutos)

**Antes de empezar (5 min antes):** abrir `https://chess-predictor-api.onrender.com/health` para despertar la API, después el dashboard, y tener a mano la pestaña **Actions** de GitHub y `/docs`. Plan B si Render falla: `docker compose up` o las dos terminales con `uv run` en local.

| Tiempo | Qué contar | Qué enseñar |
|---|---|---|
| 0:00–0:45 | El problema: ¿quién gana viendo solo las 20 primeras medias jugadas? Dataset de Lichess y por qué se descartan columnas (*leakage*) | Pestaña "Cómo funciona" |
| 0:45–1:45 | Arquitectura en capas: dashboard → gateway → API → inferencia → modelo / IA | Diagrama del README |
| 1:45–3:45 | Demo de producto: predecir la partida de ejemplo, recorrerla con el deslizador, la barra de probabilidad y la explicación de la IA. Una partida de 3 jugadas → mensaje de error claro (422) | Dashboard en Render, pestaña "Predecir" |
| 3:45–4:45 | Demo de operación: `/health` con sus checks, métricas por ruta y código, logs con `request_id` | Pestaña "Operación" |
| 4:45–5:45 | Calidad y robustez: tests y CI en verde, smoke test, errores tipados (502/504), reintentos solo de lo transitorio | GitHub Actions y `/docs` |
| 5:45–6:30 | Resultados: modelo v1 frente a v2 (+1,4 puntos con N = 20) y por qué con N = 10 no mejora | Tabla del README |
| 6:30–7:00 | Limitaciones y uso de IA en el desarrollo | Este fichero y `AI_USAGE.md` |
