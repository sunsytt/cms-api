"""Hilo en segundo plano que revisa cada N segundos si hay publicaciones programadas por generar."""
import logging
import threading

from app.clients.builder_client import get_builder_client
from app.config import get_settings
from app.database import SessionLocal
from app.dependencies import make_build_service
from app.repositories.build_repository import BuildRepository
from app.repositories.post_repository import PostRepository
from app.services.schedule_service import ScheduleService

log = logging.getLogger("cms.scheduler")


class Scheduler:
    def __init__(self, interval_seconds: int):
        self.interval = max(5, interval_seconds)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="cms-scheduler", daemon=True)

    def start(self) -> None:
        self._thread.start()
        log.info("Programador de publicaciones activo (cada %s s)", self.interval)

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                self.tick()
            except Exception:  # noqa: BLE001  (un error no debe matar el hilo)
                log.exception("Falló la revisión de publicaciones programadas")

    @staticmethod
    def tick() -> list[int]:
        builder = get_builder_client(get_settings())
        with SessionLocal() as db:
            service = ScheduleService(PostRepository(db), BuildRepository(db), make_build_service(db, builder))
            return service.run_due()
