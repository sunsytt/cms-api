from fastapi import APIRouter, Depends, Response, status

from app.dependencies import get_about_service
from app.models.schemas import AboutRead, AboutUpsert
from app.services.about_service import AboutService

router = APIRouter(prefix="/api/blogs/{blog_id}/about", tags=["Sobre mí"])


@router.get("", response_model=AboutRead)
def get_about(blog_id: int, service: AboutService = Depends(get_about_service)):
    return service.get(blog_id)


@router.put("", response_model=AboutRead)
def upsert_about(blog_id: int, data: AboutUpsert, service: AboutService = Depends(get_about_service)):
    """Crea la página 'Sobre mí' del blog o la reemplaza completa."""
    return service.upsert(blog_id, data)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_about(blog_id: int, service: AboutService = Depends(get_about_service)):
    service.delete(blog_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
