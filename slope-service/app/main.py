"""Punctul de intrare al Slope & Lift Service (FastAPI)."""
import logging
import socket
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db, init_schema, wait_for_db
from .routers import resorts, users
from .seed import seed_demo_data

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")

INSTANCE = socket.gethostname()  # in Swarm = id-ul containerului => vedem ce replica a raspuns
API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    wait_for_db()
    init_schema(seed_demo_data if settings.seed_demo_data else None)
    yield


def create_app(run_lifespan: bool = True) -> FastAPI:
    app = FastAPI(
        title="DropIn. - Slope & Lift Service",
        version="0.2.0",
        description="Monitorizarea starii partiilor de schi: statiuni, partii, instalatii, meteo, afluenta.",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan if run_lifespan else None,
    )

    @app.middleware("http")
    async def add_instance_header(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Served-By"] = INSTANCE
        return response

    app.include_router(resorts.router, prefix=API_PREFIX)
    app.include_router(users.router, prefix=API_PREFIX)

    @app.get("/api/health", tags=["health"])
    def health(db: Session = Depends(get_db)):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "instance": INSTANCE}

    return app


app = create_app()
