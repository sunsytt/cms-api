from sqlalchemy import select

from app.models.entities import ContactPage
from app.models.schemas import ContactUpsert
from app.repositories.base import BaseRepository


class ContactRepository(BaseRepository[ContactPage]):
    model = ContactPage

    def get_by_blog(self, blog_id: int) -> ContactPage | None:
        return self.db.scalar(select(ContactPage).where(ContactPage.blog_id == blog_id))

    def upsert(self, blog_id: int, data: ContactUpsert) -> ContactPage:
        """Crea la página 'Contacto' del blog o la reemplaza completa."""
        page = self.get_by_blog(blog_id)
        if page is None:
            page = ContactPage(blog_id=blog_id)
            self.db.add(page)
        page.meta_description = data.meta_description
        page.title = data.title
        page.intro = data.intro
        page.links_intro = data.links_intro
        page.links = [link.model_dump() for link in data.links]
        return self.save(page)
