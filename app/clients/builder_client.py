"""Cliente hacia el Builder (el módulo generador que ejecuta Astro)."""
from typing import Protocol

import httpx

from app.config import Settings
from app.exceptions import ExternalServiceError


class BuilderClient(Protocol):
    def build(self, payload: dict) -> dict: ...

    def download(self, path: str) -> bytes: ...


class HttpBuilderClient:
    """Llama al Builder real: POST {BUILDER_URL}/build con el contenido del CMS."""

    def __init__(self, base_url: str, timeout: float, api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = {"X-API-Key": api_key} if api_key else {}

    def download(self, path: str) -> bytes:
        """Descarga un artefacto (.zip) del Builder; el navegador nunca habla con el Builder."""
        try:
            response = httpx.get(f"{self.base_url}{path}", headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            return response.content
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"No se pudo descargar el archivo del Builder: {exc}") from exc

    def build(self, payload: dict) -> dict:
        try:
            response = httpx.post(f"{self.base_url}/build", json=payload, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            # Incluye lo que respondió el Builder (por ejemplo, el final del log de astro build)
            detail = exc.response.text[:800]
            raise ExternalServiceError(
                f"El Builder respondió {exc.response.status_code}: {detail}"
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ExternalServiceError(f"El Builder no pudo generar el sitio: {exc}") from exc


class MockBuilderClient:
    """Simula al Builder mientras ese módulo no existe. No genera ningún sitio real."""

    def build(self, payload: dict) -> dict:
        published = [post for post in payload.get("posts", []) if not post.get("draft")]
        return {
            "status": "ok",
            "mock": True,
            "outputDir": "dist/",
            "publishedPosts": len(published),
        }


    def download(self, path: str) -> bytes:
        raise ExternalServiceError("Modo simulado: no hay archivos para descargar")


def get_builder_client(settings: Settings) -> BuilderClient:
    if settings.use_mocks:
        return MockBuilderClient()
    return HttpBuilderClient(settings.builder_url, settings.http_timeout_seconds, settings.builder_api_key)