"""Contratos de entrada y salida del modelo."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from chess_predictor.config import NUMERO_DE_JUGADAS

EJEMPLO_PARTIDA = {
    "moves": "e4 e5 Nf3 Nf6 d4 d6 dxe5 dxe5 Qxd8+ Kxd8 "
    "Nxe5 Be7 Nxf7+ Ke8 Nxh8 Bb4+ Bd2 Nd5 exd5 Bd6"
}


class PartidaEntrada(BaseModel):
    # mi modelo tiene como entrada un string con las jugadas de la partida y devuelve un ganador
    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"examples": [EJEMPLO_PARTIDA]}
    )  # no se permiten campos extra
    moves: str = Field(
        min_length=1,
        description="Jugadas de la partida en formato SAN , separadas por espacios",
    )

    @field_validator("moves")
    @classmethod
    def validar_n_jugadas(cls, v):
        jugadas = v.split()
        if len(jugadas) < NUMERO_DE_JUGADAS:
            raise ValueError(
                f"se requieren al menos {NUMERO_DE_JUGADAS} jugadas, se recibieron {len(jugadas)}"
            )
        return " ".join(jugadas)


class PrediccionSalida(BaseModel):
    # mi modelo devuelve un ganador
    ganador: Literal["blancas", "negras"]
    prob_blancas: float = Field(ge=0, le=1)
    n: int
    version: str
    request_id: str | None = Field(
        default=None,
        description="Identificador de la petición (también en la cabecera X-Request-ID y en los logs)",
    )


class ExplicacionSalida(BaseModel):
    explicacion: str
    proveedor: str
    request_id: str | None = Field(
        default=None,
        description="Identificador de la petición (también en la cabecera X-Request-ID y en los logs)",
    )
