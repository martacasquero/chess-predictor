import pandas as pd

from chess_predictor.features import (
    VARIABLES,
    build_features,
    extraer_variables,
    material,
)

PARTIDA = "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6 O-O Qf6"
# Las blancas ganan la dama (Qxd8+) y una torre (Nxh8); las negras, un caballo y un peón
ATAQUE_BLANCAS = "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6"


def test_extraer_variables_partida_conocida():
    v = extraer_variables(PARTIDA, n=10)

    assert v["capturas_blancas"] == 1  # Bxc6
    assert v["capturas_negras"] == 1  # dxc6
    assert v["enroque_blancas"] == 1  # O-O
    assert v["enroque_negras"] == 0
    assert v["dama_negras"] == 1  # Qf6
    assert v["peones_blancas"] == 1  # e4
    assert v["peones_negras"] == 3  # e5, a6, dxc6
    assert v["peones_diff"] == -2  # 1 - 3


def test_solo_usa_las_n_primeras_jugadas():
    # Con n=6 el modelo no debe "ver" las capturas de las jugadas 7 y 8
    v = extraer_variables(PARTIDA, n=6)

    assert v["capturas_blancas"] == 0
    assert v["capturas_negras"] == 0
    assert v["enroque_blancas"] == 0
    assert v["material_diff"] == 0  # y tampoco el material que se pierde en ellas


def test_build_features_forma():
    df = pd.DataFrame({"moves": [PARTIDA, "d4 d5 c4 e6"]})
    X = build_features(df, n=4)

    assert X.shape == (2, 18)  # 2 partidas, 18 variables
    assert list(X.columns) == VARIABLES


def test_las_variables_salen_en_el_orden_de_VARIABLES():
    assert list(extraer_variables(PARTIDA, n=10)) == VARIABLES


# --- Material ------------------------------------------------------------------------


def test_material_inicial_es_39_por_bando():
    assert material([]) == (39, 39)


def test_material_cambio_de_alfil_por_caballo():
    # Bxc6 dxc6: cada bando pierde una pieza de 3 puntos
    v = extraer_variables(PARTIDA, n=10)
    assert (v["material_blancas"], v["material_negras"], v["material_diff"]) == (
        36,
        36,
        0,
    )


def test_material_distingue_una_dama_de_un_peon():
    # Lo que no podían ver las capturas: las dos partidas tienen el mismo número de
    # capturas por bando, pero en la segunda las blancas se llevan la dama.
    peon = extraer_variables("e4 d5 exd5 Nf6", n=4)  # blancas capturan un peón
    dama = extraer_variables("e4 e5 Qh5 Qg5 Qxg5 Nf6", n=6)  # blancas capturan la dama
    assert peon["capturas_diff"] == dama["capturas_diff"] == 1
    assert peon["material_diff"] == 1
    assert dama["material_diff"] == 9


def test_material_en_la_partida_de_ejemplo():
    v = extraer_variables(ATAQUE_BLANCAS, n=20)
    assert (v["material_blancas"], v["material_negras"], v["material_diff"]) == (
        29,
        19,
        10,
    )


def test_material_con_una_jugada_invalida_se_para_ahi():
    # "Kxe8" no es legal en la jugada 3: se cuenta la posición tras "e4 e5"
    assert material(["e4", "e5", "Kxe8", "Nf6"]) == (39, 39)
