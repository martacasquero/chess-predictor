"""Interfaz web de Chess Predictor.  Ejecutar con:  uv run streamlit run app.py"""
import glob
import json
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from chess_predictor.features import extraer_variables
from chess_predictor.llm import explain, get_client
from chess_predictor.predict import load_model, predict

load_dotenv()
st.set_page_config(page_title="Chess Predictor", page_icon="♟️", layout="centered")

EJEMPLOS = {
    "Ataque de blancas": "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6",
    "La dama negra arrasa": "d4 e6 Nf3 c5 Be3 Qb6 Qd2 Qxb2 Nc3 Qxa1+ Qd1 Qxc3+ Qd2 Qa1+ Qd1 Qxa2 Ne5 Qd5 Nxf7 Kxf7",
    "Partida tranquila": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O Re1 a6 Bb3 Ba7 h3 h6 Nbd2 Re8",
}


@st.cache_resource
def cargar(ruta):
    return load_model(ruta)


modelos = sorted(glob.glob("models/modelo_n*.joblib"))
if not modelos:
    st.error("No hay ningún modelo entrenado. Ejecuta: uv run chess-predictor train --n 20")
    st.stop()

st.title("♟️ Chess Predictor")
st.write("¿Quién ganará la partida? Un modelo de machine learning lo predice "
         "viendo **solo las primeras jugadas**, y una IA generativa lo explica.")

tab_predecir, tab_como = st.tabs(["🔮 Predecir", "⚙️ Cómo funciona"])

# ----------------------------------------------------------------- PREDECIR
with tab_predecir:
    ruta_modelo = st.selectbox("Modelo", modelos)
    bundle = cargar(ruta_modelo)
    n = bundle["n"]

    ejemplo = st.radio("Elige un ejemplo o escribe tu partida:", list(EJEMPLOS) + ["Escribir la mía"],
                       horizontal=True)
    texto_inicial = EJEMPLOS.get(ejemplo, "")
    moves = st.text_area(f"Jugadas (separadas por espacios, al menos {n})", texto_inicial, height=100)
    con_ia = st.checkbox("Explicar con IA generativa", value=True)

    if st.button("Predecir", type="primary"):
        try:
            fila = predict(bundle, [moves.strip()]).iloc[0]
        except ValueError as e:
            st.error(str(e))
            st.stop()

        prob = float(fila["prob_blancas"])
        ganador = "⚪ Blancas" if fila["ganador"] == "blancas" else "⚫ Negras"

        st.subheader(f"Ganador previsto: {ganador}")
        col1, col2 = st.columns(2)
        col1.metric("Prob. blancas", f"{prob:.0%}")
        col2.metric("Prob. negras", f"{1 - prob:.0%}")
        st.progress(prob, text="⚪ Blancas ←→ Negras ⚫")
        if 0.4 <= prob <= 0.6:
            st.info("Probabilidad cercana al 50 %: el modelo no lo tiene claro.")

        primeras = " ".join(moves.split()[:n])
        st.caption(f"El modelo solo ha visto estas {n} medias jugadas:")
        st.code(primeras, language=None)

        with st.expander("Ver las 15 variables que usa el modelo"):
            v = extraer_variables(moves, n)
            tabla = pd.DataFrame({
                "Blancas": {k: v[f"{k}_blancas"] for k in ["capturas", "jaques", "enroque", "dama", "peones"]},
                "Negras": {k: v[f"{k}_negras"] for k in ["capturas", "jaques", "enroque", "dama", "peones"]},
                "Diferencia": {k: v[f"{k}_diff"] for k in ["capturas", "jaques", "enroque", "dama", "peones"]},
            })
            st.table(tabla)

        if con_ia:
            proveedor = os.getenv("LLM_PROVIDER", "mock")
            with st.spinner(f"La IA ({proveedor}) está escribiendo..."):
                texto = explain(get_client(), primeras, n, prob)
            st.markdown(f"**🤖 Explicación de la IA ({proveedor})**")
            st.write(texto)

# ----------------------------------------------------------- CÓMO FUNCIONA
with tab_como:
    st.markdown("""
**Problema.** Viendo solo las primeras *N* medias jugadas de una partida, ¿ganarán blancas o negras?

**Datos.** 20.058 partidas de Lichess. Se quitan duplicados y tablas, y solo se usan las partidas
que siguen vivas en la jugada *N* (si ya habían terminado, sería hacer trampa).

**Pipeline**
""")
    st.code("games.csv → limpieza → variables → regresión logística → modelo .joblib\n"
            "partida nueva → modelo → predicción → explicación con IA", language=None)

    st.markdown("""
**Variables.** Para cada bando: capturas, jaques, enroque, jugadas de dama y de peón (y su diferencia).

**Modelo.** `StandardScaler` + `LogisticRegression` (scikit-learn), comparado con un modelo
de referencia que siempre dice "ganan blancas".

**IA generativa.** Mock, Ollama (local y gratis) o Hugging Face, elegidos con `LLM_PROVIDER`.
""")

    ruta_metricas = f"reports/metricas_n{bundle['n']}.json"
    if os.path.exists(ruta_metricas):
        with open(ruta_metricas) as f:
            m = json.load(f)
        st.markdown(f"**Resultados (N = {m['n']})**")
        c1, c2, c3 = st.columns(3)
        c1.metric("Accuracy modelo", f"{m['accuracy']:.1%}")
        c2.metric("Accuracy baseline", f"{m['accuracy_baseline']:.1%}")
        c3.metric("Mejora", f"+{(m['accuracy'] - m['accuracy_baseline']) * 100:.1f} pts")

    st.markdown("**¿Cuándo se decide una partida?** Accuracy según cuántas jugadas ve el modelo:")
    curva = pd.DataFrame({"Modelo": [0.538, 0.561, 0.616, 0.677],
                          "Baseline": [0.522, 0.519, 0.517, 0.513]},
                         index=pd.Index([10, 20, 30, 40], name="N (medias jugadas)"))
    st.line_chart(curva)
