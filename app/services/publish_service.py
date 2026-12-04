"""Publica en GitHub Pages el resultado de una generación (blog o landing)."""
import io
import posixpath
import zipfile
from datetime import datetime, timezone

from app.clients.github_client import GitHubClient
from app.exceptions import ConflictError, NotFoundError
from app.models.entities import Build
from app.repositories.blog_repository import BlogRepository
from app.repositories.build_repository import BuildRepository
from app.services.build_service import BuildService

MAX_FILES = 5000
MAX_BYTES = 200 * 1024 * 1024


def pages_url(repo: str) -> str:
    owner, name = repo.split("/", 1)
    if name.lower() == f"{owner.lower()}.github.io":
        return f"https://{owner}.github.io/"
    return f"https://{owner}.github.io/{name}/"


def read_site_zip(data: bytes) -> dict[str, bytes]:
    """Lee el .zip del Builder a un dict ruta→contenido, rechazando rutas peligrosas y tamaños absurdos."""
    files: dict[str, bytes] = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            path = posixpath.normpath(info.filename.replace("\\", "/"))
            if path.startswith(("/", "../")) or path == ".." or ".." in path.split("/") or path.startswith(".git/"):
                raise ConflictError(f"El .zip contiene una ruta no permitida: {info.filename}")
            total += info.file_size
            if len(files) >= MAX_FILES or total > MAX_BYTES:
                raise ConflictError("El sitio generado es demasiado grande para publicarlo")
            files[path] = archive.read(info)
    if "index.html" not in files:
        raise ConflictError("El .zip no tiene index.html: no parece un sitio generado")
    return files


class PublishService:
    def __init__(
        self,
        blogs: BlogRepository,
        builds: BuildRepository,
        build_service: BuildService,
        github: GitHubClient,
    ):
        self.blogs = blogs
        self.builds = builds
        self.build_service = build_service
        self.github = github

    def publish(self, build_id: int, kind: str) -> dict:
        if kind not in ("blog", "landing"):
            raise NotFoundError("Solo se puede publicar 'blog' o 'landing'")
        build: Build = self.build_service.get(build_id)
        if build.status != "success":
            raise ConflictError("Esta generación no terminó correctamente: no se puede publicar")
        blog = self.blogs.get(build.blog_id)
        if blog is None:
            raise NotFoundError("El sitio de esta generación ya no existe")
        repo = blog.blog_repo if kind == "blog" else blog.landing_repo
        if not repo:
            raise ConflictError(
                f"Configura el repositorio de GitHub de {'el blog' if kind == 'blog' else 'la landing'} en Sitios"
            )
        data, _ = self.build_service.download(build_id, kind)
        files = read_site_zip(data)
        message = f"Publicado desde el CMS (generación #{build_id})"
        outcome = self.github.publish(repo, blog.publish_branch or "main", files, message)

        record = {
            "repo": repo,
            "branch": blog.publish_branch or "main",
            "commit": outcome["commit"],
            "files": outcome["files"],
            "url": pages_url(repo),
            "at": datetime.now(timezone.utc).isoformat(),
            "mock": bool(outcome.get("mock")),
        }
        # Se reasigna el dict completo: SQLAlchemy no detecta cambios dentro de un JSON mutable.
        result = dict(build.result or {})
        result["published"] = {**result.get("published", {}), kind: record}
        build.result = result
        self.builds.save(build)
        return record