"""Capa SERVICES: reglas de negocio. No conocen HTTP ni SQL directo."""
from sqlalchemy.exc import IntegrityError

from app.exceptions import ConflictError, NotFoundError
from app.models.entities import Blog
from app.models.schemas import BlogCreate, BlogUpdate
from app.repositories.blog_repository import BlogRepository
from app.repositories.template_repository import TemplateRepository
from app.services._common import apply_updates

_SLUG_TAKEN = "Ya existe un blog con ese slug"


class BlogService:
    def __init__(self, blogs: BlogRepository, templates: TemplateRepository):
        self.blogs = blogs
        self.templates = templates

    def list(self) -> list[Blog]:
        return self.blogs.list_all()

    def get(self, blog_id: int) -> Blog:
        blog = self.blogs.get(blog_id)
        if blog is None:
            raise NotFoundError(f"El blog {blog_id} no existe")
        return blog

    def create(self, data: BlogCreate) -> Blog:
        if self.blogs.get_by_slug(data.slug):
            raise ConflictError(_SLUG_TAKEN)
        try:
            return self.blogs.add(Blog(**data.model_dump()))
        except IntegrityError as exc:
            raise ConflictError(_SLUG_TAKEN) from exc

    def update(self, blog_id: int, data: BlogUpdate) -> Blog:
        blog = self.get(blog_id)
        if data.default_template_id is not None and self.templates.get(data.default_template_id) is None:
            raise NotFoundError(f"La plantilla {data.default_template_id} no existe")
        apply_updates(blog, data, nullable=("site_url", "default_template_id", "blog_repo", "landing_repo"))        
        try:
            return self.blogs.save(blog)
        except IntegrityError as exc:
            raise ConflictError(_SLUG_TAKEN) from exc

    def delete(self, blog_id: int) -> None:
        self.blogs.delete(self.get(blog_id))
