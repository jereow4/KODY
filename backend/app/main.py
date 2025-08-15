from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import os
from .core.config import settings
from .api.v1.routes.generate import router as generate_router
from .api.v1.routes.tasks import router as tasks_router
from .api.v1.routes.stream import router as stream_router
from .models.sd_runner import SDRunner
from .db.mongo_client import get_mongo_client

app = FastAPI(title="SD Backend Prototype", version="0.2.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sd_runner: SDRunner | None = None

@app.on_event("startup")
async def startup_event():
    global sd_runner
    # Initialize Mongo client (non-blocking)
    await get_mongo_client()
    # Initialize SD runner in a background thread only for synchronous path usage
    loop = asyncio.get_running_loop()
    def init_runner():
        nonlocal sd_runner
        runner = SDRunner(
            default_model=settings.DEFAULT_MODEL,
            fast_model=settings.FAST_MODEL,
            hq_model=settings.HQ_MODEL,
            device="cuda" if settings.USE_CUDA else "cpu",
            hf_token=settings.HF_TOKEN,
        )
        # lazy load model only if needed (commented out to avoid heavy startup)
        # runner.load()
        sd_runner = runner
    await loop.run_in_executor(None, init_runner)
    app.state.sd_runner = sd_runner

@app.get("/healthz")
async def health():
    return {"status": "ok"}

# include API routers
app.include_router(generate_router, prefix="/v1")
app.include_router(tasks_router, prefix="/v1")
app.include_router(stream_router, prefix="/v1")
