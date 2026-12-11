import socket
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .db import init_db, wait_for_db
from .routers import resorts, users

HOSTNAME = socket.gethostname()


@asynccontextmanager
async def lifespan(app):
    wait_for_db()
    init_db()
    yield


app = FastAPI(title="DropIn", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)
app.include_router(resorts.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")


# shows which replica answered
@app.middleware("http")
async def served_by(request, call_next):
    response = await call_next(request)
    response.headers["X-Served-By"] = HOSTNAME
    return response
