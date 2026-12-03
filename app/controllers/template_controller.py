from fastapi import APIRouter, Depends, Response, status

from app.dependencies import get_template_service
from app.models.schemas import TemplateCreate, TemplateOptions, TemplateRead, TemplateUpdate
from app.services.template_service import TemplateService

router = APIRouter(prefix="/api/templates", tags=["Plantillas"])


@router.get("", response_model=list[TemplateRead])
def list_templates(service: TemplateService = Depends(get_template_service)):
    return service.list()


@router.get("/options", response_model=TemplateOptions)
def template_options(service: TemplateService = Depends(get_template_service)):
    """Tipografías, bloques y límites que acepta el editor de plantillas."""
    return service.options()


@router.get("/{template_id}", response_model=TemplateRead)
def get_template(template_id: int, service: TemplateService = Depends(get_template_service)):
    return service.get(template_id)


@router.post("", response_model=TemplateRead, status_code=status.HTTP_201_CREATED)
def create_template(data: TemplateCreate, service: TemplateService = Depends(get_template_service)):
    return service.create(data)


@router.put("/{template_id}", response_model=TemplateRead)
def update_template(
    template_id: int, data: TemplateUpdate, service: TemplateService = Depends(get_template_service)
):
    return service.update(template_id, data)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: int, service: TemplateService = Depends(get_template_service)):
    service.delete(template_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
