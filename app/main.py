from fastapi import FastAPI 
from app.routers import prediccion_router, explicacion_router,health_router
app = FastAPI(
    description = "API para predecir el ganador de una partida de ajedrez a partir de las primeras jugadas",
    title = "Chess Predictor API",
    version = "1.0.0"
)

#orquestador de routers 
#primero los incluyo
app.include_router(prediccion_router.router)
app.include_router(explicacion_router.router)
app.include_router(health_router.router)
