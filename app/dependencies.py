"""Arma cada service con sus repositories y clients (inyección de dependencias de FastAPI)."""
from fastapi import Depends
from sqlalchemy.orm import Session

from app.clients.github_client import GitHubClient, get_github_client
from app.clients.builder_client import BuilderClient, get_builder_client
from app.clients.metrics_client import MetricsClient, get_metrics_client
from app.config import Settings, get_settings
from app.database import SessionLocal, get_db
from app.repositories.about_repository import AboutRepository
from app.repositories.blog_repository import BlogRepository
from app.repositories.build_repository import BuildRepository
from app.repositories.contact_repository import ContactRepository
from app.repositories.landing_repository import LandingRepository
from app.repositories.post_repository import PostRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.template_repository import TemplateRepository
from app.services.about_service import AboutService
from app.services.blog_service import BlogService
from app.services.build_service import BuildService
from app.services.contact_service import ContactService
from app.services.landing_service import LandingService
from app.services.metrics_service import MetricsService
from app.services.post_service import PostService
from app.services.project_service import ProjectService
from app.services.template_service import TemplateService
from app.services.publish_service import PublishService


def get_builder(settings: Settings = Depends(get_settings)) -> BuilderClient:
    return get_builder_client(settings)

def get_github(settings: Settings = Depends(get_settings)) -> GitHubClient:
    return get_github_client(settings)

def get_metrics(settings: Settings = Depends(get_settings)) -> MetricsClient:
    return get_metrics_client(settings)


def get_blog_service(db: Session = Depends(get_db)) -> BlogService:
    return BlogService(BlogRepository(db), TemplateRepository(db))


def get_post_service(db: Session = Depends(get_db)) -> PostService:
    return PostService(PostRepository(db), BlogRepository(db), TemplateRepository(db))


def get_project_service(db: Session = Depends(get_db)) -> ProjectService:
    return ProjectService(ProjectRepository(db), BlogRepository(db))


def get_landing_service(db: Session = Depends(get_db)) -> LandingService:
    return LandingService(LandingRepository(db), BlogRepository(db))


def get_about_service(db: Session = Depends(get_db)) -> AboutService:
    return AboutService(AboutRepository(db), BlogRepository(db))


def get_contact_service(db: Session = Depends(get_db)) -> ContactService:
    return ContactService(ContactRepository(db), BlogRepository(db))

def get_session_factory():
    """Fábrica de sesiones para tareas en segundo plano (los tests la sustituyen)."""
    return SessionLocal


def get_build_runner(
    factory=Depends(get_session_factory), builder: BuilderClient = Depends(get_builder)
):
    """Devuelve la función que ejecuta una generación con su PROPIA sesión de base de datos."""

    def runner(build_id: int, content: dict) -> None:
        with factory() as db:
            try:
                make_build_service(db, builder).execute(build_id, content)
            except Exception:  # noqa: BLE001  (el error ya quedó guardado en la generación)
                pass

    return runner

def make_build_service(db: Session, builder: BuilderClient) -> BuildService:
    """Arma el BuildService; lo usan tanto la API como el programador en segundo plano."""
    return BuildService(
        BlogRepository(db),
        PostRepository(db),
        ProjectRepository(db),
        LandingRepository(db),
        BuildRepository(db),
        builder,
        AboutRepository(db),
        ContactRepository(db),
        TemplateRepository(db),
    )


def get_build_service(
    db: Session = Depends(get_db), builder: BuilderClient = Depends(get_builder)
) -> BuildService:
    return make_build_service(db, builder)


def get_template_service(db: Session = Depends(get_db)) -> TemplateService:
    return TemplateService(TemplateRepository(db))


def get_metrics_service(
    db: Session = Depends(get_db), metrics: MetricsClient = Depends(get_metrics)
) -> MetricsService:
    return MetricsService(BlogRepository(db), metrics)

def get_publish_service(
    db: Session = Depends(get_db),
    builder: BuilderClient = Depends(get_builder),
    github: GitHubClient = Depends(get_github),
) -> PublishService:
    return PublishService(
        BlogRepository(db), BuildRepository(db), make_build_service(db, builder), github
    )
