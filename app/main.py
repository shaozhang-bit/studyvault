"""StudyVault: FastAPI + MCP sample application for TPL6213.

Run locally:   uvicorn app.main:app --reload
API docs:      http://127.0.0.1:8000/docs
MCP endpoint:  http://127.0.0.1:8000/mcp   (needs Authorization: Bearer <JWT>)
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .database import init_db
from .errors import register_handlers
from .mcp_server import build_mcp_asgi_app, mcp
from .routers import auth, external, files, notes

logging.basicConfig(level=logging.INFO)

mcp_asgi = build_mcp_asgi_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()                            # runs once at start-up
    async with mcp.session_manager.run():  # MCP needs its session manager running
        yield                            # the server handles requests here


app = FastAPI(
    title="StudyVault API",
    description="Notes and file storage with JWT auth, async requests and an MCP server.",
    version="1.0.0",
    lifespan=lifespan,
)
register_handlers(app)

app.include_router(auth.router)
app.include_router(notes.router)
app.include_router(files.router)
app.include_router(external.router)
app.mount("/mcp", mcp_asgi)
app.mount("/static", StaticFiles(directory=config.BASE_DIR / "static"), name="static")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(config.BASE_DIR / "static" / "index.html")


@app.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok"}


@app.get("/boom", tags=["system"], include_in_schema=False)
def boom() -> dict:
    """Deliberate bug, to show the global error handler during the training."""
    return {"result": 1 / 0}