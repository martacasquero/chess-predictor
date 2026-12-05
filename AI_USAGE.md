# Uso de IA

## Herramientas

| Herramienta | Proveedor | Modelo | Uso |
|---|---|---|---|
| Claude | Anthropic | Claude Opus 5.5 | Asistente de programación en el Proyecto III: revisión de código, ayuda con los tests, README |


## Decisiones propias

- **Proyecto II:** el problema, el dataset, N = 20, las columnas descartadas por data leakage, el baseline, las variables, el modelo y la organización de carpetas y ficheros.
- **Proyecto III:** seguir la estructura (`schemas` → `inference` → `app/` → `frontend/gateway.py`), fijar N = 20 en la API, que `/explicar` reciba solo las jugadas y calcule la probabilidad en la API (para que no se pueda explicar una probabilidad inventada), que cada cliente de IA tenga un atributo `nombre` para saber qué proveedor se ha usado de verdad, el código. 

## Código escrito por mí, revisado con la IA
 
La IA los revisó, ejecutándolos, y propuso correcciones que acepté. Por ejemplo: usar `split()` en vez de `split(" ")`, llamar a mi `predict()` en lugar de pasar texto al modelo, recibir el modelo con `ModeloDep` en vez de como parámetro del cuerpo, el formato de `responses`, `True` en vez de `true`, y que `/health` responda "degradado" en lugar de fallar.


## Cómo lo he verificado

Los 92 tests pasan con `uv run pytest`. Además, he probado la API desde `/docs` y con `curl` (401, 422 y 503 incluidos) y el dashboard con la API arrancada.