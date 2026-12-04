"""Cliente hacia la API de métricas (GraphQL, con MongoDB detrás)."""
from datetime import date, timedelta
from typing import Protocol

import httpx

from app.config import Settings
from app.exceptions import ExternalServiceError

# El CMS pide solo los campos que necesita la interfaz.
METRICS_QUERY = """
query Metricas($blogId: Int!, $dias: Int!) {
  metricas(blogId: $blogId, dias: $dias) {
    visitas
    visitantesUnicos
    dias
    porDia { fecha visitas visitantesUnicos }
    topArticulos { ruta visitas visitantesUnicos }
    referidores { origen visitas }
  }
}
"""


class MetricsClient(Protocol):
    def get_metrics(self, blog_id: int, days: int = 30) -> dict: ...


class GraphQLMetricsClient:
    def __init__(self, url: str, timeout: float, api_key: str = ""):
        self.url = url
        self.timeout = timeout
        self.headers = {"X-API-Key": api_key} if api_key else {}

    def get_metrics(self, blog_id: int, days: int = 30) -> dict:
        body = {"query": METRICS_QUERY, "variables": {"blogId": blog_id, "dias": days}}
        try:
            response = httpx.post(self.url, json=body, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ExternalServiceError(f"La API de métricas no respondió: {exc}") from exc

        if payload.get("errors"):
            raise ExternalServiceError(f"La API de métricas devolvió errores: {payload['errors']}")
        data = (payload.get("data") or {}).get("metricas")
        if data is None:
            raise ExternalServiceError("La API de métricas no devolvió datos para este blog")
        return data


class MockMetricsClient:
    """Datos de relleno mientras USE_MOCKS=true; no son analíticas reales."""

    mock = True

    def get_metrics(self, blog_id: int, days: int = 30) -> dict:
        today = date.today()
        per_day = []
        for i in range(days):
            day = today - timedelta(days=days - 1 - i)
            visits = 10 * blog_id + (i * 7) % 23
            per_day.append({"fecha": day.isoformat(), "visitas": visits, "visitantesUnicos": max(1, visits * 3 // 5)})
        total = sum(d["visitas"] for d in per_day)
        return {
            "visitas": total,
            "visitantesUnicos": sum(d["visitantesUnicos"] for d in per_day),
            "dias": days,
            "porDia": per_day,
            "topArticulos": [{"ruta": "/blog/ejemplo", "visitas": total // 2, "visitantesUnicos": total // 3}],
            "referidores": [{"origen": "www.google.com", "visitas": total // 4}],
        }


def get_metrics_client(settings: Settings) -> MetricsClient:
    if settings.use_mocks:
        return MockMetricsClient()
    return GraphQLMetricsClient(settings.metrics_url, settings.http_timeout_seconds, settings.metrics_api_key)