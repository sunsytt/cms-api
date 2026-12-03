from sqlalchemy import select

from app.models.entities import AboutPage
from app.models.schemas import AboutUpsert
from app.repositories.base import BaseRepository


class AboutRepository(BaseRepository[AboutPage]):
    model = AboutPage

    def get_by_blog(self, blog_id: int) -> AboutPage | None:
        return self.db.scalar(select(AboutPage).where(AboutPage.blog_id == blog_id))

    def upsert(self, blog_id: int, data: AboutUpsert) -> AboutPage:
        """Crea la página 'Sobre mí' del blog o la reemplaza completa."""
        page = self.get_by_blog(blog_id)
        if page is None:
            page = AboutPage(blog_id=blog_id)
            self.db.add(page)
        page.meta_description = data.meta_description
        page.title = data.title
        page.intro_paragraphs = list(data.intro_paragraphs)
        page.timeline_title = data.timeline_title
        page.timeline = [entry.model_dump() for entry in data.timeline]
        page.learning_title = data.learning_title
        page.learning_now = list(data.learning_now)
        return self.save(page)
