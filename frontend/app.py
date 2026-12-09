"""Chess Predictor · interfaz web (Streamlit).

Arranque, con la API encendida en otra terminal:
    uv run uvicorn app.main:app --reload       # terminal 1
    uv run streamlit run frontend/app.py       # terminal 2

Esta página solo se ocupa de la PRESENTACIÓN. Todo lo que sabe del modelo, de
la IA y del estado del servicio lo pide a la API a través de gateway.py.
"""

import html

import chess
import chess.svg
import gateway
import pandas as pd
import streamlit as st

from chess_predictor.config import NUMERO_DE_JUGADAS as N

EJEMPLOS = {
    "Ataque de blancas": "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6",
    "La dama negra arrasa": "d4 e6 Nf3 c5 Be3 Qb6 Qd2 Qxb2 Nc3 Qxa1+ Qd1 Qxc3+ Qd2 Qa1+ Qd1 Qxa2 Ne5 Qd5 Nxf7 Kxf7",
    "Partida tranquila": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O Re1 a6 Bb3 Ba7 h3 h6 Nbd2 Re8",
}
ESCRIBIR = "Escribir la mía"

COLORES_TABLERO = {
    "square light": "#ebecd0",
    "square dark": "#739552",
    "square light lastmove": "#f5f682",
    "square dark lastmove": "#b9ca43",
}
COLOR_CODIGO = {"200": "#4caf50", "401": "#f2c94c", "422": "#f2994a", "503": "#e5534b"}
COLOR_OTRO = {"2": "#81c784", "4": "#d4a373", "5": "#b71c1c"}  # resto de 2xx, 4xx y 5xx

st.set_page_config(page_title="Chess Predictor", page_icon="♟️", layout="wide")
st.markdown(
    """
    <style>
      .block-container { padding-top: 2rem; }
      .veredicto { border-radius: 14px; padding: 18px 22px; margin: 4px 0 14px; }
      .veredicto.blancas { background: #f7f4ec; color: #1d1d1d; border: 1px solid #d9d0bd; }
      .veredicto.negras  { background: #1f232b; color: #f3f3f3; border: 1px solid #3a404c; }
      .veredicto .etiqueta { font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; opacity: .65; }
      .veredicto .ganador  { font-size: 2.1rem; font-weight: 700; line-height: 1.2; }
      .veredicto .detalle  { font-size: .95rem; opacity: .8; }
      .tablero { display: flex; gap: 10px; justify-content: center; align-items: stretch; }
      .tablero svg { max-width: 100%; height: auto; border-radius: 6px; }
      .evalbar { width: 30px; border-radius: 6px; overflow: hidden; display: flex; flex-direction: column;
                 border: 1px solid #777; font: 600 11px sans-serif; }
      .evalbar .negras  { background: #2a2a2a; color: #eee; display: flex; justify-content: center; padding-top: 4px; }
      .evalbar .blancas { background: #f2f2f2; color: #222; display: flex; justify-content: center;
                          align-items: flex-end; padding-bottom: 4px; }
      .jugadas { font-family: ui-monospace, monospace; font-size: .92rem; line-height: 1.7; }
      .jugadas .fuera { opacity: .35; }
      .jugadas .actual { background: #f5f682; color: #111; border-radius: 4px; padding: 0 3px; }
      .explicacion { border-left: 4px solid #8b5cf6; background: rgba(139, 92, 246, .08);
                     border-radius: 6px; padding: 12px 16px; margin-top: 8px; }
      .punto { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Utilidades de presentación ------------------------------------------------------


def construir_tablero(jugadas: list[str], hasta: int):
    """Tablero tras `hasta` medias jugadas → (tablero, última jugada, error o None)."""
    tablero = chess.Board()
    ultima = None
    for i, san in enumerate(jugadas[:hasta]):
        try:
            ultima = tablero.push_san(san)
        except ValueError:
            return (
                tablero,
                ultima,
                f"La jugada {i + 1} ({san}) no es válida: el tablero se para ahí.",
            )
    return tablero, ultima, None


def html_tablero(tablero: chess.Board, ultima, prob_blancas: float | None) -> str:
    """Tablero en SVG con la barra de probabilidad a la izquierda, como en Lichess."""
    svg = chess.svg.board(tablero, lastmove=ultima, size=440, colors=COLORES_TABLERO)
    barra = ""
    if prob_blancas is not None:
        p = prob_blancas
        barra = (
            f'<div class="evalbar" title="Probabilidad de que ganen blancas">'
            f'<div class="negras" style="flex:{1 - p:.3f}">{1 - p:.0%}</div>'
            f'<div class="blancas" style="flex:{p:.3f}">{p:.0%}</div></div>'
        )
    return f'<div class="tablero">{barra}{svg}</div>'


def html_jugadas(jugadas: list[str], posicion: int) -> str:
    """Jugadas numeradas; la actual resaltada y las que el modelo no ve, atenuadas."""
    partes = []
    for i, san in enumerate(jugadas):
        texto = f"{i // 2 + 1}. {san}" if i % 2 == 0 else san
        clases = []
        if i >= N:
            clases.append("fuera")
        if i == posicion - 1:
            clases.append("actual")
        partes.append(f'<span class="{" ".join(clases)}">{html.escape(texto)}</span>')
    return f'<div class="jugadas">{" ".join(partes)}</div>'


def formato_duracion(segundos: int) -> str:
    horas, resto = divmod(int(segundos), 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{horas}h {minutos:02d}m {segundos:02d}s"


def normalizar(moves: str) -> str:
    return " ".join(moves.split())


def mostrar_errores(respuesta: gateway.Respuesta) -> None:
    for mensaje in respuesta.errores:
        st.error(mensaje)


# --- Barra lateral: estado de la API -------------------------------------------------

if st.session_state.get("api_despierta"):
    salud = gateway.consultar_salud()
else:
    # Primera carga de la sesión: si la API está dormida (Render gratuito), se espera
    # a que despierte en lugar de mostrar un error.
    with st.spinner(
        "Conectando con la API… En Render puede tardar hasta un minuto en despertar."
    ):
        salud = gateway.esperar_api()
    st.session_state.api_despierta = salud.ok

with st.sidebar:
    st.markdown("## ♟️ Chess Predictor")
    st.caption("¿Quién ganará la partida viendo solo el principio?")
    if salud.ok:
        estado = salud.datos.get("status", "?")
        color = "#4caf50" if estado == "ok" else "#f2a93b"
        st.markdown(
            f'<span class="punto" style="background:{color}"></span> API <b>{html.escape(estado)}</b>',
            unsafe_allow_html=True,
        )
        st.caption(
            f"Modelo {salud.datos.get('version_modelo', '?')} · "
            f"IA: {salud.datos.get('proveedor_ia', '?')}"
        )
    else:
        st.markdown(
            '<span class="punto" style="background:#e5534b"></span> API <b>sin conexión</b>',
            unsafe_allow_html=True,
        )
        mostrar_errores(salud)
    st.divider()
    st.caption(f"API: `{gateway.url_api()}`")
    st.link_button(
        "📄 Documentación de la API",
        f"{gateway.url_api()}/docs",
        use_container_width=True,
    )

st.session_state.setdefault(
    "prediccion", None
)  # (jugadas normalizadas, PrediccionSalida)
st.session_state.setdefault(
    "explicacion", None
)  # (jugadas normalizadas, ExplicacionSalida)

tab_predecir, tab_operacion, tab_como = st.tabs(
    ["🔮 Predecir", "📊 Operación", "⚙️ Cómo funciona"]
)

# --- PREDECIR ----------------------------------------------------------------------------

with tab_predecir:
    col_tablero, col_panel = st.columns([1.15, 1], gap="large")

    with col_panel:
        st.markdown("### ¿Quién ganará?")
        ejemplo = st.selectbox("Partida", list(EJEMPLOS) + [ESCRIBIR], key="ejemplo")
        moves = st.text_area(
            f"Jugadas en notación SAN (al menos {N} medias jugadas)",
            value=EJEMPLOS.get(ejemplo, ""),
            height=110,
            key=f"moves_{ejemplo}",
            placeholder="e4 e5 Nf3 Nc6 Bc4 ...",
        )
        jugadas = moves.split()
        actuales = normalizar(moves)

        if st.button(
            "Predecir", type="primary", use_container_width=True, key="boton_predecir"
        ):
            with st.spinner("Consultando el modelo..."):
                respuesta = gateway.predecir(moves)
            st.session_state.explicacion = None
            if respuesta.ok:
                st.session_state.prediccion = (actuales, respuesta.datos)
            else:
                st.session_state.prediccion = None
                mostrar_errores(respuesta)

        guardada = st.session_state.prediccion
        prediccion = guardada[1] if guardada and guardada[0] == actuales else None
        if guardada and prediccion is None:
            st.info("Has cambiado las jugadas: pulsa **Predecir** otra vez.")

        if prediccion is not None:
            p = prediccion.prob_blancas
            ganan_blancas = prediccion.ganador == "blancas"
            confianza = max(p, 1 - p)
            st.markdown(
                f'<div class="veredicto {prediccion.ganador}">'
                f'<div class="etiqueta">Ganador previsto</div>'
                f'<div class="ganador">{"⚪ Blancas" if ganan_blancas else "⚫ Negras"}</div>'
                f'<div class="detalle">con un {confianza:.0%} de probabilidad</div></div>',
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns(2)
            c1.metric("Prob. blancas", f"{p:.0%}")
            c2.metric("Prob. negras", f"{1 - p:.0%}")
            if 0.4 <= p <= 0.6:
                st.info("Probabilidad cercana al 50 %: el modelo no lo tiene claro.")
            st.caption(
                f"Modelo {prediccion.version} · ha visto {prediccion.n} medias jugadas"
            )

            if st.button(
                "🤖 Explicar con IA", use_container_width=True, key="boton_explicar"
            ):
                with st.spinner("La IA está escribiendo..."):
                    respuesta = gateway.explicar(moves)
                if respuesta.ok:
                    st.session_state.explicacion = (actuales, respuesta.datos)
                else:
                    mostrar_errores(respuesta)

            guardada_ia = st.session_state.explicacion
            if guardada_ia and guardada_ia[0] == actuales:
                ia = guardada_ia[1]
                st.markdown(
                    f'<div class="explicacion"><b>🤖 Explicación ({html.escape(ia.proveedor)})</b>'
                    f"<br>{html.escape(ia.explicacion)}</div>",
                    unsafe_allow_html=True,
                )

    with col_tablero:
        if jugadas:
            posicion = st.slider(
                "Avanza por la partida",
                min_value=0,
                max_value=len(jugadas),
                value=min(len(jugadas), N),
                key=f"posicion_{actuales}",
                help=f"El modelo solo ve las {N} primeras medias jugadas.",
            )
        else:
            posicion = 0
        tablero, ultima, error = construir_tablero(jugadas, posicion)
        prob = prediccion.prob_blancas if prediccion is not None else None
        st.markdown(html_tablero(tablero, ultima, prob), unsafe_allow_html=True)
        if error:
            st.warning(error)
        if posicion > N:
            st.caption(
                f"⚠️ Estás viendo la media jugada {posicion}: el modelo no la tiene en cuenta."
            )
        if jugadas:
            st.markdown(html_jugadas(jugadas, posicion), unsafe_allow_html=True)

# --- OPERACIÓN ---------------------------------------------------------------------------

with tab_operacion:
    cabecera, boton = st.columns([5, 1])
    cabecera.markdown("### Estado del servicio")
    boton.button("🔄 Actualizar", use_container_width=True, key="actualizar")

    if not salud.ok:
        mostrar_errores(salud)
    else:
        d = salud.datos
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Estado", d.get("status", "?").upper())
        c2.metric(
            f"Modelo {d.get('version_modelo', '')}",
            "Cargado" if d.get("modelo_cargado") else "No disponible",
        )
        c3.metric("IA generativa", d.get("proveedor_ia", "?"))
        configurado = d.get("proveedor_ia_configurado")
        if configurado and configurado != d.get("proveedor_ia"):
            st.warning(
                f"LLM_PROVIDER es «{configurado}», pero se está usando «{d.get('proveedor_ia')}»."
                " Revisa la configuración de la IA (por ejemplo, falta HF_TOKEN)."
            )
        c4.metric("Encendida", formato_duracion(d.get("segundos_encendida", 0)))
        checks = d.get("checks", {})
        if checks:
            st.caption(
                "Checks: "
                + " · ".join(
                    f"{'✅' if valor == 'ok' else '❌'} {nombre}"
                    for nombre, valor in checks.items()
                )
            )

        st.markdown("### Métricas")
        metricas = gateway.obtener_metricas()
        if not metricas.ok:
            mostrar_errores(metricas)
        else:
            m = metricas.datos
            total = m.get("peticiones_totales", 0)
            errores = m.get("errores", 0)
            c1, c2, c3 = st.columns(3)
            c1.metric("Peticiones", total)
            c2.metric(
                "Errores (4xx y 5xx)",
                f"{errores} ({errores / total:.0%})" if total else "0",
            )
            c3.metric("Latencia media", f"{m.get('latencia_media_ms', 0):.1f} ms")

            filas = [
                {"Ruta": ruta, "Código": codigo, "Peticiones": veces}
                for ruta, codigos in m.get("por_ruta", {}).items()
                for codigo, veces in codigos.items()
            ]
            if filas:
                tabla = (
                    pd.DataFrame(filas)
                    .pivot_table(
                        index="Ruta",
                        columns="Código",
                        values="Peticiones",
                        fill_value=0,
                    )
                    .sort_index(axis=1)
                )
                colores = [
                    COLOR_CODIGO.get(str(c), COLOR_OTRO.get(str(c)[0], "#888888"))
                    for c in tabla.columns
                ]
                st.caption("Peticiones por ruta y código de respuesta")
                st.bar_chart(tabla, color=colores, horizontal=True)

        st.markdown("### Logs recientes")
        lineas = st.slider("Líneas", 10, 200, 30, step=10, key="lineas_log")
        logs = gateway.obtener_logs(lineas)
        if not logs.ok:
            mostrar_errores(logs)
        elif not logs.datos:
            st.caption("Todavía no hay logs.")
        else:
            st.code("\n".join(logs.datos), language=None)

# --- CÓMO FUNCIONA -----------------------------------------------------------------------

with tab_como:
    st.markdown(
        f"""
**Problema.** Viendo solo las primeras *{N}* medias jugadas de una partida, ¿ganarán blancas o negras?

**Datos.** 20.058 partidas de Lichess. Se quitan duplicados y tablas, y solo se usan las partidas
que siguen vivas en la jugada *{N}* (si ya habían terminado, sería hacer trampa).

**Arquitectura**
"""
    )
    st.code(
        "Streamlit (frontend/app.py)\n"
        "   └─ gateway.py ──HTTP + X-API-Key──▶ FastAPI (app/)\n"
        "                                         ├─ /predecir  → inference.py → modelo sklearn\n"
        "                                         ├─ /explicar  → inference.py → IA generativa\n"
        "                                         └─ /health · /metricas · /logs  (operación)",
        language=None,
    )
    st.markdown(
        """
**Variables.** Para cada bando: capturas, jaques, enroque, jugadas de dama y de peón, y el **material**
que le queda (peón 1, caballo y alfil 3, torre 5, dama 9), reproduciendo la partida con python-chess.
De cada una, el valor de blancas, el de negras y la diferencia: 18 variables.

**Modelo.** `StandardScaler` + `LogisticRegression` (scikit-learn), comparado con un modelo
de referencia que siempre dice "ganan blancas".

**IA generativa.** Mock, Ollama (local y gratis) o Hugging Face, elegidos con `LLM_PROVIDER`.

**Resultados (N = 20, conjunto de test).** Modelo v2, con las variables de material.
"""
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Accuracy modelo v2", "57,5 %", "+1,4 pts frente a v1")
    c2.metric("Accuracy baseline", "51,9 %")
    c3.metric("Mejora sobre el baseline", "+5,6 pts")

    st.markdown(
        "**¿Cuándo se decide una partida?** Accuracy según cuántas medias jugadas ve el modelo:"
    )
    curva = pd.DataFrame(
        {
            "Modelo v2 (con material)": [0.533, 0.575, 0.637, 0.701],
            "Modelo v1": [0.538, 0.561, 0.616, 0.677],
            "Baseline": [0.522, 0.519, 0.517, 0.513],
        },
        index=pd.Index([10, 20, 30, 40], name="Medias jugadas"),
    )
    st.line_chart(curva)
