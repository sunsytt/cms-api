from fastapi import APIRouter, Depends, Query

from app.dependencies import get_metrics_service
from app.models.schemas import MetricsRead
from app.services.metrics_service import MetricsService

router = APIRouter(tags=["Métricas"])


@router.get("/api/metrics/{blog_id}", response_model=MetricsRead)
def get_metrics(
    blog_id: int,
    days: int = Query(30, ge=1, le=365, description="Cuántos días hacia atrás"),
    service: MetricsService = Depends(get_metrics_service),
):
    return service.get(blog_id, days)