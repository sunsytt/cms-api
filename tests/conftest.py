import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("SCHEDULER_ENABLED", "false")  # las pruebas no arrancan hilos

import app.models  # noqa: F401
from app.config import get_settings
from app.clients.builder_client import BuilderClient
from app.database import Base, get_db
from app.dependencies import get_builder
from app.dependencies import get_builder, get_session_factory
from app.exceptions import ExternalServiceError
from app.main import app

@pytest.fixture(autouse=True)
def _panel_sin_contrasena(monkeypatch):
    """Las pruebas no dependen del ADMIN_PASSWORD del .env local; las de acceso la fijan por su cuenta."""
    monkeypatch.setattr(get_settings(), "admin_password", "")

@pytest.fixture()
def testing_session():
    # SQLite en memoria solo para pruebas; la API real usa PostgreSQL.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def client(testing_session):
    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: testing_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


class FailingBuilder:
    def build(self, payload: dict) -> dict:
        raise ExternalServiceError("Builder caído")
    def download(self, path: str) -> bytes:
        raise ExternalServiceError("Builder caído")


@pytest.fixture()
def failing_builder() -> BuilderClient:
    app.dependency_overrides[get_builder] = lambda: FailingBuilder()
    yield
    app.dependency_overrides.pop(get_builder, None)

    def download(self, path: str) -> bytes:
        raise ExternalServiceError("Builder caído")    
