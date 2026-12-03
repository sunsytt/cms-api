from app.exceptions import NotFoundError
from app.models.entities import ContactPage
from app.models.schemas import ContactUpsert
from app.repositories.blog_repository import BlogRepository
from app.repositories.contact_repository import ContactRepository


class ContactService:
    def __init__(self, pages: ContactRepository, blogs: BlogRepository):
        self.pages = pages
        self.blogs = blogs

    def _require_blog(self, blog_id: int) -> None:
        if self.blogs.get(blog_id) is None:
            raise NotFoundError(f"El blog {blog_id} no existe")

    def get(self, blog_id: int) -> ContactPage:
        self._require_blog(blog_id)
        page = self.pages.get_by_blog(blog_id)
        if page is None:
            raise NotFoundError(f"El blog {blog_id} aún no tiene página 'Contacto'")
        return page

    def upsert(self, blog_id: int, data: ContactUpsert) -> ContactPage:
        self._require_blog(blog_id)
        return self.pages.upsert(blog_id, data)

    def delete(self, blog_id: int) -> None:
        self.pages.delete(self.get(blog_id))
