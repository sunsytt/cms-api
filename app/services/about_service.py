from app.exceptions import NotFoundError
from app.models.entities import AboutPage
from app.models.schemas import AboutUpsert
from app.repositories.about_repository import AboutRepository
from app.repositories.blog_repository import BlogRepository


class AboutService:
    def __init__(self, pages: AboutRepository, blogs: BlogRepository):
        self.pages = pages
        self.blogs = blogs

    def _require_blog(self, blog_id: int) -> None:
        if self.blogs.get(blog_id) is None:
            raise NotFoundError(f"El blog {blog_id} no existe")

    def get(self, blog_id: int) -> AboutPage:
        self._require_blog(blog_id)
        page = self.pages.get_by_blog(blog_id)
        if page is None:
            raise NotFoundError(f"El blog {blog_id} aún no tiene página 'Sobre mí'")
        return page

    def upsert(self, blog_id: int, data: AboutUpsert) -> AboutPage:
        self._require_blog(blog_id)
        return self.pages.upsert(blog_id, data)

    def delete(self, blog_id: int) -> None:
        self.pages.delete(self.get(blog_id))
