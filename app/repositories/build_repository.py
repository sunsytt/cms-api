from datetime import datetime, timezone

from sqlalchemy import select

from app.models.entities import Build
from app.repositories.base import BaseRepository


class BuildRepository(BaseRepository[Build]):
    model = Build

    def start(self, blog_id: int) -> Build:
        return self.add(Build(blog_id=blog_id, status="running"))

    def finish(self, build: Build, *, result: dict | None = None, error: str | None = None) -> Build:
        build.status = "failed" if error else "success"
        build.result = result
        build.error = error
        build.finished_at = datetime.now(timezone.utc)
        return self.save(build)
    
    def running_for_blog(self, blog_id: int) -> Build | None:
        return self.db.scalar(
            select(Build).where(Build.blog_id == blog_id, Build.status == "running").limit(1)
        )    

    def list_by_blog(self, blog_id: int, limit: int = 20) -> list[Build]:
        query = (
            select(Build)
            .where(Build.blog_id == blog_id)
            .order_by(Build.requested_at.desc(), Build.id.desc())
            .limit(limit)
        )
        return list(self.db.scalars(query))

    def last_requested_at(self, blog_id: int, status: str) -> datetime | None:
        """Cuándo se pidió la última generación con ese estado ('success' o 'failed')."""
        return self.db.scalar(
            select(Build.requested_at)
            .where(Build.blog_id == blog_id, Build.status == status)
            .order_by(Build.requested_at.desc())
            .limit(1)
        )
