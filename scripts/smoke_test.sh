#!/usr/bin/env bash
# Smoke test: comprueba en pocos segundos que una API desplegada funciona.
#
# Uso:
#   API_KEY=<clave> scripts/smoke_test.sh                                   # local
#   API_KEY=<clave> scripts/smoke_test.sh https://chess-predictor-api.onrender.com
#
# Sale con código 0 si todo va bien y con 1 en cuanto falla una comprobación.
set -euo pipefail

BASE="${1:-http://127.0.0.1:8000}"
BASE="${BASE%/}"
: "${API_KEY:?Define API_KEY con la clave de la API}"
PARTIDA='{"moves": "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6"}'

fallo() { echo "FALLO: $1" >&2; exit 1; }
codigo() { curl -s -o /dev/null -w "%{http_code}" --max-time 90 "$@"; }

echo "Smoke test contra $BASE"

# 1. /health responde 200 y status ok (90 s de margen: en Render puede estar despertando)
curl -sf --max-time 90 "$BASE/health" | grep -q '"status":"ok"' \
  || fallo "/health no responde 200 con status ok"
echo "  ok  GET /health"

# 2. Sin API key → 401
[ "$(codigo -X POST "$BASE/predecir" -H 'Content-Type: application/json' -d "$PARTIDA")" = "401" ] \
  || fallo "/predecir sin API key no devuelve 401"
echo "  ok  POST /predecir sin clave → 401"

# 3. Con API key → 200 con ganador y request_id
curl -sf --max-time 90 -X POST "$BASE/predecir" \
  -H 'Content-Type: application/json' -H "X-API-Key: $API_KEY" -d "$PARTIDA" \
  | grep -q '"ganador":"blancas".*"request_id"' \
  || fallo "/predecir no devuelve la predicción esperada"
echo "  ok  POST /predecir → ganador y request_id"

# 4. Partida demasiado corta → 422
[ "$(codigo -X POST "$BASE/predecir" -H 'Content-Type: application/json' -H "X-API-Key: $API_KEY" -d '{"moves": "e4 e5"}')" = "422" ] \
  || fallo "/predecir con 2 jugadas no devuelve 422"
echo "  ok  POST /predecir con 2 jugadas → 422"

# 5. /explicar → 200 con explicación
curl -sf --max-time 150 -X POST "$BASE/explicar" \
  -H 'Content-Type: application/json' -H "X-API-Key: $API_KEY" -d "$PARTIDA" \
  | grep -q '"explicacion"' \
  || fallo "/explicar no devuelve una explicación"
echo "  ok  POST /explicar → explicación"

echo "OK"
