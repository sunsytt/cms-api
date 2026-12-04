"""Cliente de GitHub: publica una carpeta de archivos como UN commit en una rama (GitHub Pages)."""
import base64
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

import httpx

from app.exceptions import ExternalServiceError

API = "https://api.github.com"


class GitHubClient(Protocol):
    def publish(self, repo: str, branch: str, files: dict[str, bytes], message: str) -> dict: ...


class HttpGitHubClient:
    """Usa la API Git Data de GitHub (blobs → árbol → commit → rama). No necesita tener git instalado.

    El árbol del commit se arma SOLO con los archivos recibidos, así que el sitio publicado
    queda idéntico al generado (se borra lo que ya no existe). Se conserva un CNAME existente.
    """

    def __init__(self, token: str, timeout: float = 60.0, transport: httpx.BaseTransport | None = None):
        self.http = httpx.Client(
            base_url=API,
            timeout=timeout,
            transport=transport,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

    # --- helpers
    def _call(self, method: str, path: str, ok: tuple[int, ...] = (200, 201), **kwargs):
        try:
            response = self.http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"No se pudo conectar con GitHub: {type(exc).__name__}") from exc
        if response.status_code in ok:
            return response
        if response.status_code in (401, 403):
            hint = "el token no es válido o no tiene permiso de escritura sobre ese repositorio"
        elif response.status_code == 404:
            hint = "el repositorio no existe o el token no tiene acceso a él"
        elif response.status_code == 409:
            hint = "el repositorio está vacío: crea un primer commit (por ejemplo con un README)"
        else:
            hint = response.text[:200]
        raise ExternalServiceError(f"GitHub respondió {response.status_code}: {hint}")

    def _blob(self, repo: str, content: bytes) -> str:
        body = {"content": base64.b64encode(content).decode("ascii"), "encoding": "base64"}
        return self._call("POST", f"/repos/{repo}/git/blobs", json=body).json()["sha"]

    # --- API
    def publish(self, repo: str, branch: str, files: dict[str, bytes], message: str) -> dict:
        ref = self._call("GET", f"/repos/{repo}/git/ref/heads/{branch}", ok=(200, 404))
        parent = ref.json()["object"]["sha"] if ref.status_code == 200 else None

        files = dict(files)
        if parent and "CNAME" not in files:  # el dominio propio vive en este archivo; borrarlo lo desconectaría
            old = self._call("GET", f"/repos/{repo}/contents/CNAME", ok=(200, 404), params={"ref": branch})
            if old.status_code == 200 and old.json().get("content"):
                files["CNAME"] = base64.b64decode(old.json()["content"])
        files[".nojekyll"] = b"\n"  # sin esto Pages (Jekyll) ignora carpetas que empiezan con "_" como _astro

        with ThreadPoolExecutor(max_workers=8) as pool:
            shas = list(pool.map(lambda item: self._blob(repo, item[1]), files.items()))
        tree = [
            {"path": path, "mode": "100644", "type": "blob", "sha": sha}
            for path, sha in zip(files, shas, strict=True)
        ]
        tree_sha = self._call("POST", f"/repos/{repo}/git/trees", json={"tree": tree}).json()["sha"]
        commit = self._call(
            "POST",
            f"/repos/{repo}/git/commits",
            json={"message": message, "tree": tree_sha, "parents": [parent] if parent else []},
        ).json()["sha"]
        if parent:
            self._call("PATCH", f"/repos/{repo}/git/refs/heads/{branch}", json={"sha": commit, "force": False})
        else:
            self._call("POST", f"/repos/{repo}/git/refs", json={"ref": f"refs/heads/{branch}", "sha": commit})
        return {"commit": commit, "files": len(files)}


class MockGitHubClient:
    """Con USE_MOCKS=true no se toca GitHub: solo se simula el resultado."""

    def publish(self, repo: str, branch: str, files: dict[str, bytes], message: str) -> dict:
        return {"commit": "0" * 40, "files": len(files) + 1, "mock": True}


def get_github_client(settings) -> GitHubClient:
    if settings.use_mocks:
        return MockGitHubClient()
    if not settings.github_token:
        raise ExternalServiceError("Falta GITHUB_TOKEN en el .env del CMS para publicar en GitHub Pages")
    return HttpGitHubClient(settings.github_token, settings.http_timeout_seconds)