"""Publicación programada: genera el sitio cuando llega la hora de un artículo."""
import logging
from datetime import datetime, timedelta

from app.models.timeutil import to_naive_utc, utcnow
from app.repositories.build_repository import BuildRepository
from app.repositories.post_repository import PostRepository
from app.services.build_service import BuildService
from app.exceptions import ConflictError, ExternalServiceError
from app.services.publish_service import PublishService

log = logging.getLogger("cms.scheduler")
RETRY_AFTER = timedelta(minutes=10)  # si una generación automática falla, se reintenta pasado este tiempo


class ScheduleService:
    def __init__(
        self,
        posts: PostRepository,
        builds: BuildRepository,
        build_service: BuildService,
        publisher: PublishService | None = None,
    ):
        self.posts = posts
        self.builds = builds
        self.build_service = build_service
        self.publisher = publisher  # si existe, además de generar sube el sitio a GitHub Pages

    def run_due(self, now: datetime | None = None) -> list[int]:
        """Genera los blogs que tienen artículos programados ya vencidos y sin generar. Devuelve sus ids."""
        now = now or utcnow()
        latest_due: dict[int, datetime] = {}
        for post in self.posts.list_due(now):
            latest_due[post.blog_id] = max(latest_due.get(post.blog_id, post.publish_at), post.publish_at)

        built: list[int] = []
        for blog_id, due_at in latest_due.items():
            # Ya hay una generación correcta pedida después de esa hora: el artículo ya salió en ella.
            last_ok = to_naive_utc(self.builds.last_requested_at(blog_id, "success"))
            if last_ok is not None and last_ok >= due_at:
                continue
            # No martillar al Builder si acaba de fallar.
            last_failed = to_naive_utc(self.builds.last_requested_at(blog_id, "failed"))
            if last_failed is not None and now - last_failed < RETRY_AFTER:
                continue
            try:
                build = self.build_service.run(blog_id)
                self._publish(build.id)
            except ConflictError:
                continue  # ya hay una generación en curso; se revisa en la siguiente vuelta
            except ExternalServiceError as exc:
                log.error("Publicación programada: falló la generación del blog %s: %s", blog_id, exc.message)
        return built

    def _publish(self, build_id: int) -> None:
        """Sube el blog y la landing si el sitio tiene repositorio configurado; un fallo no tumba al programador."""
        if self.publisher is None:
            return
        for kind in ("blog", "landing"):
            try:
                self.publisher.publish(build_id, kind)
                log.info("Publicación programada: %s de la generación %s subido a GitHub", kind, build_id)
            except ConflictError:
                continue  # ese sitio no tiene repositorio para este tipo (o no hay archivo): no es un error
            except ExternalServiceError as exc:
                log.error("Publicación programada: no se pudo subir %s (generación %s): %s", kind, build_id, exc.message)
