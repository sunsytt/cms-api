from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.controllers import (
    about_controller,
    blog_controller,
    build_controller,
    contact_controller,
    landing_controller,
    metrics_controller,
    post_controller,
    project_controller,
    template_controller,
    auth_controller,
)
from app.config import get_settings
from app.auth import require_auth
from app.exceptions import ConflictError, ExternalServiceError, NotFoundError
from app.scheduler import Scheduler


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    scheduler = Scheduler(settings.scheduler_interval_seconds) if settings.scheduler_enabled else None
    if scheduler:
        scheduler.start()
    yield
    if scheduler:
        scheduler.stop()


app = FastAPI(title="API del CMS", version="0.2.0", lifespan=lifespan)

# La interfaz (alojada en Vercel) es la única que consume esta API. Restringe los
# orígenes a su dominio real antes de desplegar.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    about_controller,
    contact_controller,
    blog_controller,
    post_controller,
    project_controller,
    landing_controller,
    build_controller,
    metrics_controller,
    template_controller,
):
    app.include_router(module.router, dependencies=[Depends(require_auth)])
app.include_router(auth_controller.router)  # el inicio de sesión es la única ruta abierta (además de /health)


@app.exception_handler(NotFoundError)
async def not_found_handler(_: Request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(ConflictError)
async def conflict_handler(_: Request, exc: ConflictError):
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(ExternalServiceError)
async def external_handler(_: Request, exc: ExternalServiceError):
    return JSONResponse(status_code=502, content={"detail": exc.message})


@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok"}
