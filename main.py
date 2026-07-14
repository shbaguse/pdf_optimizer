import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from utils.session_manager import init_session_dir, cleanup_expired_sessions
from routers.pdf_router     import router as pdf_router
from routers.image_router   import router as image_router
from routers.convert_router import router as convert_router

CLEANUP_INTERVAL = int(os.getenv("CLEANUP_INTERVAL_MINUTES", "5"))

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_session_dir()
    scheduler.add_job(
        cleanup_expired_sessions,
        "interval",
        minutes=CLEANUP_INTERVAL,
        id="cleanup_sessions",
    )
    scheduler.start()
    print(f"[Startup] PDF & Image Resizer running. Cleanup setiap {CLEANUP_INTERVAL} menit.")
    yield
    # Shutdown
    scheduler.shutdown(wait=False)
    print("[Shutdown] Scheduler stopped.")


app = FastAPI(
    title="PDF & Image Resizer",
    description="Resize PDF (via Ghostscript) dan Image (via Pillow). File auto-delete setelah 15 menit.",
    version="1.0.0",
    lifespan=lifespan,
)

# Static & Templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Routers
app.include_router(pdf_router)
app.include_router(image_router)
app.include_router(convert_router)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
async def health():
    return {"status": "ok", "service": "pdf-image-resizer"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("APP_PORT", "8088"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
