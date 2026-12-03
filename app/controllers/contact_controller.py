from fastapi import APIRouter, Depends, Response, status

from app.dependencies import get_contact_service
from app.models.schemas import ContactRead, ContactUpsert
from app.services.contact_service import ContactService

router = APIRouter(prefix="/api/blogs/{blog_id}/contact", tags=["Contacto"])


@router.get("", response_model=ContactRead)
def get_contact(blog_id: int, service: ContactService = Depends(get_contact_service)):
    return service.get(blog_id)


@router.put("", response_model=ContactRead)
def upsert_contact(
    blog_id: int, data: ContactUpsert, service: ContactService = Depends(get_contact_service)
):
    """Crea la página 'Contacto' del blog o la reemplaza completa."""
    return service.upsert(blog_id, data)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(blog_id: int, service: ContactService = Depends(get_contact_service)):
    service.delete(blog_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
