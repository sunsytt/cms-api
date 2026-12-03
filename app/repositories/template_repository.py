from sqlalchemy import select, update

from app.models.entities import Blog, Post, Template
from app.repositories.base import BaseRepository


class TemplateRepository(BaseRepository[Template]):
    model = Template

    def list_all(self) -> list[Template]:
        return list(self.db.scalars(select(Template).order_by(Template.is_builtin.desc(), Template.id)))

    def get_by_slug(self, slug: str) -> Template | None:
        return self.db.scalar(select(Template).where(Template.slug == slug))

    def get_many(self, ids: set[int]) -> list[Template]:
        if not ids:
            return []
        return list(self.db.scalars(select(Template).where(Template.id.in_(ids))))

    def detach(self, template_id: int) -> None:
        """Quita la plantilla de los artículos y blogs que la usan (sin depender del ON DELETE del motor)."""
        self.db.execute(update(Post).where(Post.template_id == template_id).values(template_id=None))
        self.db.execute(update(Blog).where(Blog.default_template_id == template_id).values(default_template_id=None))
