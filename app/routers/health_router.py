from fastapi import APIRouter 

router = APIRouter()

@router.get("/health", tags = ["salud de la API"])
def health_check(): 
    """Endpoint para comprobar que la API esta viva y funcionando."""
    return {
  "status": "ok",
  "version_modelo": "1.0.0",
  "modelo_cargado": true,
  "proveedor_ia": "ollama",
  "segundos_encendida": 1234
}
