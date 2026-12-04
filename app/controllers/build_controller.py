from fastapi import APIRouter, BackgroundTasks, Depends, Response

from app.dependencies import get_build_runner, get_build_service, get_publish_service
from app.models.schemas import BuildRead, BuildRequest
from app.services.build_service import BuildService
from app.services.publish_service import PublishService

router = APIRouter(tags=["Generación"])


@router.post("/api/build", response_model=BuildRead, status_code=202)
def build_site(
    request: BuildRequest,
    background: BackgroundTasks,
    service: BuildService = Depends(get_build_service),
    runner=Depends(get_build_runner),
):
    """Registra la generación y la ejecuta en segundo plano. Consulta GET /api/build/{id} hasta que
    el estado deje de ser 'running'. Publicar en Vercel es un paso aparte."""
    build, content = service.start(request.blog_id)
    background.add_task(runner, build.id, content)
    return build


@router.get("/api/build/{build_id}", response_model=BuildRead)
def get_build(build_id: int, service: BuildService = Depends(get_build_service)):
    return service.get(build_id)


@router.get("/api/build/{build_id}/download/{kind}")
def download_build(build_id: int, kind: str, service: BuildService = Depends(get_build_service)):
    """Descarga el .zip ('blog' o 'landing'). El CMS lo pide al Builder, que no es público."""
    data, filename = service.download(build_id, kind)
    return Response(
        data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/blogs/{blog_id}/builds", response_model=list[BuildRead])
def list_builds(blog_id: int, service: BuildService = Depends(get_build_service)):
    return service.list_by_blog(blog_id)

@router.post("/api/build/{build_id}/publish/{kind}")
def publish_build(build_id: int, kind: str, service: PublishService = Depends(get_publish_service)):
    """Sube el sitio generado ('blog' o 'landing') al repositorio de GitHub Pages configurado en el sitio."""
    return service.publish(build_id, kind)