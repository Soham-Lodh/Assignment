from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.db.init_db import init_db
from app.db.session import SessionLocal


def autonomous_boot() -> None:
    from scripts.seed_data import seed

    seed()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    autonomous_boot()
    yield


app = FastAPI(title="Apex Close", version="0.1.0", description="Autonomous month-end close orchestration for Apex Capital Partners", lifespan=lifespan)
app.include_router(router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent.parent / "frontend"), name="static")


@app.get("/health/live")
def health_live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def health_ready() -> dict[str, str]:
    with SessionLocal() as db:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
    return {"status": "ready"}


@app.get("/")
def dashboard() -> FileResponse:
    return FileResponse(Path(__file__).parent.parent / "frontend" / "index.html")
