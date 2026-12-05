"""Convierte las jugadas (texto) en variables numéricas para el modelo."""

import chess
import pandas as pd

# Valor clásico de cada pieza. El rey no cuenta: nunca se captura.
VALORES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}

CONTEOS = ["capturas", "jaques", "enroque", "dama", "peones"]
# Nombres de las variables, en el orden en que las genera extraer_variables.
# El cargador los compara con los del modelo guardado para no mezclar versiones.
VARIABLES = [
    f"{nombre}_{lado}"
    for nombre in [*CONTEOS, "material"]
    for lado in ("blancas", "negras", "diff")
]


def contar(jugadas):
    """Cuenta capturas, jaques, enroque, jugadas de dama y de peón."""
    return {
        "capturas": sum("x" in j for j in jugadas),
        "jaques": sum("+" in j for j in jugadas),
        "enroque": int(any(j.startswith("O-O") for j in jugadas)),
        "dama": sum(j.startswith("Q") for j in jugadas),
        "peones": sum(j[0].islower() for j in jugadas),
    }


def material(jugadas):
    """Material de cada bando (blancas, negras) tras jugar `jugadas` en un tablero real.

    Al empezar, cada bando tiene 39 puntos (8 peones, 2 caballos, 2 alfiles,
    2 torres y la dama). Si una jugada no es válida, se cuenta el material de
    la última posición a la que se ha podido llegar.
    """
    tablero = chess.Board()
    for san in jugadas:
        try:
            tablero.push_san(san)
        except ValueError:
            break

    def total(color):
        return sum(
            len(tablero.pieces(tipo, color)) * valor for tipo, valor in VALORES.items()
        )

    return total(chess.WHITE), total(chess.BLACK)


def extraer_variables(moves, n):
    """Variables de una partida usando solo sus n primeras medias jugadas."""
    jugadas = moves.split()[:n]
    blancas = contar(jugadas[0::2])
    negras = contar(jugadas[1::2])

    fila = {}
    for nombre in CONTEOS:
        fila[f"{nombre}_blancas"] = blancas[nombre]
        fila[f"{nombre}_negras"] = negras[nombre]
        fila[f"{nombre}_diff"] = blancas[nombre] - negras[nombre]

    material_blancas, material_negras = material(jugadas)
    fila["material_blancas"] = material_blancas
    fila["material_negras"] = material_negras
    fila["material_diff"] = material_blancas - material_negras
    return fila


def build_features(df, n):
    """Aplica extraer_variables a todas las partidas → tabla X para el modelo."""
    filas = [extraer_variables(m, n) for m in df["moves"]]
    return pd.DataFrame(filas, columns=VARIABLES)
