from app.clients.builder_client import BuilderClient
from datetime import timedelta
from urllib.parse import urlparse
from app.config import get_settings

from app.exceptions import ConflictError, ExternalServiceError, NotFoundError
from app.models.timeutil import to_naive_utc, utcnow
from app.models.entities import Build
from app.models.schemas import (
    AboutRead,
    BlogRead,
    ContactRead,
    LandingRead,
    PostRead,
    ProjectRead,
    TemplateRead,
)
from app.repositories.about_repository import AboutRepository
from app.repositories.blog_repository import BlogRepository
from app.repositories.build_repository import BuildRepository
from app.repositories.contact_repository import ContactRepository
from app.repositories.landing_repository import LandingRepository
from app.repositories.post_repository import PostRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.template_repository import TemplateRepository

STALE_AFTER = timedelta(minutes=15)

class BuildService:
    """Coordina la generación: arma el contenido, se lo pasa al Builder y registra el resultado.

    "Subir" a Vercel NO pasa por aquí: según el diseño, lo hace la interfaz.
    """

    def __init__(
        self,
        blogs: BlogRepository,
        posts: PostRepository,
        projects: ProjectRepository,
        landings: LandingRepository,
        builds: BuildRepository,
        builder: BuilderClient,
        abouts: AboutRepository,
        contacts: ContactRepository,
        templates: TemplateRepository,
    ):
        self.blogs = blogs
        self.posts = posts
        self.projects = projects
        self.landings = landings
        self.builds = builds
        self.builder = builder
        self.abouts = abouts
        self.contacts = contacts
        self.templates = templates

    def _collect_content(self, blog_id: int) -> dict:
        blog = self.blogs.get(blog_id)
        if blog is None:
            raise NotFoundError(f"El blog {blog_id} no existe")
        landing = self.landings.get_by_blog(blog_id)
        about = self.abouts.get_by_blog(blog_id)
        contact = self.contacts.get_by_blog(blog_id)
        post_reads = [
            PostRead.model_validate(p) for p in self.posts.list_by_blog(blog_id, include_drafts=True)
        ]
        wanted = {r.template_id for r in post_reads if r.template_id} | (
            {blog.default_template_id} if blog.default_template_id else set()
        )
        used = {t.id: t for t in self.templates.get_many(wanted)}

        posts = []
        for read in post_reads:
            item = read.model_dump(mode="json")
            # Un artículo programado para el futuro viaja como borrador: el Builder no lo incluye todavía.
            item["draft"] = read.status != "published"
            item["template"] = used[read.template_id].slug if read.template_id in used else None
            posts.append(item)
        blog_data = BlogRead.model_validate(blog).model_dump(mode="json")
        blog_data["default_template"] = (
            used[blog.default_template_id].slug if blog.default_template_id in used else None
        )
        public = get_settings().metrics_public_url.rstrip("/")
        blog_data["metrics_script_url"] = f"{public}/beacon.js" if public else None
        return {
            "blog": blog_data,
            "posts": posts,
            "templates": [
                TemplateRead.model_validate(t).model_dump(mode="json", include={"slug", "tokens", "blocks"})
                for t in used.values()
            ],
            "projects": [
                ProjectRead.model_validate(p).model_dump(mode="json")
                for p in self.projects.list_by_blog(blog_id)
            ],
            "landing": LandingRead.model_validate(landing).model_dump(mode="json") if landing else None,
            "about": AboutRead.model_validate(about).model_dump(mode="json") if about else None,
            "contact": ContactRead.model_validate(contact).model_dump(mode="json") if contact else None,
        }

    def start(self, blog_id: int) -> tuple[Build, dict]:
        """Registra una generación 'running' y devuelve (build, contenido). No llama al Builder."""
        content = self._collect_content(blog_id)
        running = self.builds.running_for_blog(blog_id)
        if running is not None:
            started = to_naive_utc(running.requested_at)
            if utcnow() - started < STALE_AFTER:
                raise ConflictError("Ya hay una generación en curso para este sitio")
            # Quedó "running" por un reinicio del servidor: se marca como fallida y se continúa.
            self.builds.finish(running, error="Generación interrumpida (el servidor se reinició)")
        return self.builds.start(blog_id), content

    def execute(self, build_id: int, content: dict) -> Build:
        """Llama al Builder y guarda el resultado. Pensado para correr en segundo plano."""
        build = self.get(build_id)
        try:
            result = self.builder.build(content)
        except ExternalServiceError as exc:
            self.builds.finish(build, error=exc.message)
            raise
        except Exception as exc:  # noqa: BLE001
            self.builds.finish(build, error=f"Error inesperado: {exc}")
            raise
        return self.builds.finish(build, result=self._with_proxy_links(build.id, result))

    def run(self, blog_id: int) -> Build:
        """Versión síncrona (la usa el programador de publicaciones)."""
        build, content = self.start(blog_id)
        return self.execute(build.id, content)

    @staticmethod
    def _with_proxy_links(build_id: int, result: dict) -> dict:
        """Cambia los zipUrl del Builder por rutas del CMS; así el Builder puede ser privado."""
        out = dict(result)
        for kind in ("blog", "landing"):
            part = out.get(kind)
            if isinstance(part, dict) and part.get("zipUrl"):
                part = dict(part)
                part["builderPath"] = urlparse(part["zipUrl"]).path
                part["zipUrl"] = f"/api/build/{build_id}/download/{kind}"
                out[kind] = part
        return out

    def download(self, build_id: int, kind: str) -> tuple[bytes, str]:
        build = self.get(build_id)
        part = (build.result or {}).get(kind) if kind in ("blog", "landing") else None
        if not isinstance(part, dict) or not part.get("builderPath"):
            raise NotFoundError("Esta generación no tiene ese archivo")
        return self.builder.download(part["builderPath"]), f"{kind}-{build_id}.zip"

    def get(self, build_id: int) -> Build:
        build = self.builds.get(build_id)
        if build is None:
            raise NotFoundError(f"La generación {build_id} no existe")
        return build

    def list_by_blog(self, blog_id: int) -> list[Build]:
        if self.blogs.get(blog_id) is None:
            raise NotFoundError(f"El blog {blog_id} no existe")
        return self.builds.list_by_blog(blog_id)
