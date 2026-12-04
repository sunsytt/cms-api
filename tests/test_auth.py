import time

import pytest

from app import auth
from app.config import get_settings


@pytest.fixture()
def protected(monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", "secreta-larga")
    auth.clear_failures()
    yield
    auth.clear_failures()


def login(client, password="secreta-larga"):
    return client.post("/api/auth/login", json={"password": password})


def test_panel_is_open_when_no_password_is_configured(client):
    assert client.get("/api/auth/status").json() == {"required": False}
    assert client.get("/api/blogs").status_code == 200


def test_routes_require_a_token_when_password_is_set(client, protected):
    assert client.get("/api/auth/status").json() == {"required": True}
    assert client.get("/api/blogs").status_code == 401
    assert client.post("/api/build", json={"blogId": 1}).status_code == 401
    assert client.get("/api/build/1/download/blog").status_code == 401
    assert client.get("/health").status_code == 200  # salud abierta (balanceador de carga)


def test_login_gives_a_working_token(client, protected):
    token = login(client).json()["token"]
    ok = client.get("/api/blogs", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200


def test_wrong_password_and_forged_tokens_are_rejected(client, protected):
    assert login(client, "mala").status_code == 401
    assert client.get("/api/blogs", headers={"Authorization": "Bearer 9999999999.abc"}).status_code == 401
    assert client.get("/api/blogs", headers={"Authorization": "Bearer basura"}).status_code == 401


def test_expired_token_is_rejected(client, protected):
    past = int(time.time()) - 10
    token = f"{past}.{auth._sign(past)}"  # firma válida pero vencida
    assert client.get("/api/blogs", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_login_is_rate_limited_after_repeated_failures(client, protected):
    for _ in range(auth.MAX_FAILS):
        assert login(client, "mala").status_code == 401
    assert login(client, "mala").status_code == 429
    assert login(client).status_code == 429  # ni siquiera la correcta mientras dure el bloqueo


def test_changing_the_password_invalidates_old_sessions(client, protected, monkeypatch):
    token = login(client).json()["token"]
    monkeypatch.setattr(get_settings(), "admin_password", "otra-distinta")
    assert client.get("/api/blogs", headers={"Authorization": f"Bearer {token}"}).status_code == 401