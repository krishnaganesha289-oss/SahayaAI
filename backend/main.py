from fastapi import FastAPI

from backend.api.routes import router


app = FastAPI(
    title="Sahaya AI API",
    description=(
        "Local REST API for Sahaya AI chat, Ollama inference, "
        "and PDF understanding."
    ),
    version="1.0.0",
)
app.include_router(router)


@app.get("/", include_in_schema=False)
def root():
    return {
        "name": "Sahaya AI API",
        "docs": "/docs",
        "health": "/api/health",
    }
