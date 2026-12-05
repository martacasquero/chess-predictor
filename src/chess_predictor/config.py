"""Configuración del proyecto. La ruta del modelo se puede cambiar con MODEL_PATH."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # src/chess_predictor/config.py -> raíz
NUMERO_DE_JUGADAS = 20
RUTA_MODELO = Path(
    os.environ.get(
        "MODEL_PATH", RAIZ / "models" / f"modelo_n{NUMERO_DE_JUGADAS}.joblib"
    )
)
VERSION_MODELO = "2.0.0"  # 2.0.0: añade las variables de material
