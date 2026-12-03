from datetime import timedelta

import pytest

from app.clients.builder_client import MockBuilderClient
from app.dependencies import get_builder, make_build_service
from app.exceptions import ExternalServiceError
from app.main import app
from app.models.schemas import FONT_STACKS
from app.models.timeutil import utcnow
from app.repositories.build_repository import BuildRepository
from app.repositories.post_repository import PostRepository
from app.services.schedule_service import ScheduleService
from tests.test_api import BLOG, POST, make_blog

NEW_TEMPLATE = {
    "name": "Mi diseño",
    "description": "Prueba",
    "tokens": {
        "background": "#FFFFFF", "surface": "#F8FAFC", "text": "#0F172A", "muted": "#64748B",
        "accent": "#C9D58B", "link": "#5C6B2E", "border": "#E2E8F0",
        "heading_font": "Lora", "body_font": "Inter",
        "base_size": 18, "line_height": 1.8, "content_width": 68, "radius": 12,
    },
    "blocks": {k: {"bg": "#F0F7EA", "border": "#75C97F"} for k in ("nota", "consejo", "advertencia", "cita")},
}


def iso(dt):
    return dt.replace(microsecond=0).isoformat() + "Z"


# ----------------------------------------------------------------- plantillas
def test_builtin_templates_are_seeded_and_locked(client):
    items = client.get("/api/templates").json()
    slugs = [t["slug"] for t in items]
    assert slugs == ["clasico", "editorial", "menta", "oscuro", "minimal"]
    assert all(t["is_builtin"] for t in items)
    # idempotente: pedirlas otra vez no duplica
    assert len(client.get("/api/templates").json()) == 5

    first = items[0]
    assert client.put(f"/api/templates/{first['id']}", json={"name": "x"}).status_code == 409
    assert client.delete(f"/api/templates/{first['id']}").status_code == 409


def test_classic_template_matches_current_blog_design(client):
    classic = client.get("/api/templates").json()[0]["tokens"]
    # Estos son los valores reales de tailwind.config.mjs / global.css del blog original
    assert classic["accent"] == "#C9D58B" and classic["link"] == "#5C6B2E"
    assert classic["text"] == "#0F172A" and classic["muted"] == "#64748B"
    assert (classic["heading_font"], classic["body_font"]) == ("Poppins", "Inter")
    assert classic["content_width"] == 70


def test_options_match_validation(client):
    options = client.get("/api/templates/options").json()
    assert {f["name"] for f in options["fonts"]} == set(FONT_STACKS)
    assert [b["key"] for b in options["blocks"]] == ["nota", "consejo", "advertencia", "cita"]
    for field, limit in options["limits"].items():
        for edge in (limit["min"], limit["max"]):
            tokens = {**NEW_TEMPLATE["tokens"], field: edge}
            assert client.post("/api/templates", json={**NEW_TEMPLATE, "tokens": tokens}).status_code == 201, field
        for beyond in (limit["min"] - 1, limit["max"] + 1):
            tokens = {**NEW_TEMPLATE["tokens"], field: beyond}
            assert client.post("/api/templates", json={**NEW_TEMPLATE, "tokens": tokens}).status_code == 422, field


def test_template_crud_and_unique_slug(client):
    a = client.post("/api/templates", json=NEW_TEMPLATE)
    b = client.post("/api/templates", json=NEW_TEMPLATE)
    assert a.status_code == b.status_code == 201
    assert (a.json()["slug"], b.json()["slug"]) == ("mi-diseno", "mi-diseno-2")
    assert a.json()["is_builtin"] is False

    tokens = {**NEW_TEMPLATE["tokens"], "accent": "#112233"}
    updated = client.put(f"/api/templates/{a.json()['id']}", json={"tokens": tokens})
    assert updated.status_code == 200 and updated.json()["tokens"]["accent"] == "#112233"
    assert client.delete(f"/api/templates/{a.json()['id']}").status_code == 204
    assert client.get(f"/api/templates/{a.json()['id']}").status_code == 404


@pytest.mark.parametrize(
    "patch",
    [
        {"accent": "#000;}body{display:none"},  # intento de inyectar CSS
        {"accent": "red"},
        {"accent": "#12345"},
        {"heading_font": "Comic Sans'; }"},
        {"base_size": "16px;color:red"},
    ],
)
def test_template_rejects_unsafe_values(client, patch):
    body = {**NEW_TEMPLATE, "tokens": {**NEW_TEMPLATE["tokens"], **patch}}
    assert client.post("/api/templates", json=body).status_code == 422


def test_deleting_template_detaches_posts_and_blog(client):
    blog_id = make_blog(client)
    tpl = client.post("/api/templates", json=NEW_TEMPLATE).json()
    client.put(f"/api/blogs/{blog_id}", json={"default_template_id": tpl["id"]})
    post = client.post(f"/api/blogs/{blog_id}/posts", json={**POST, "template_id": tpl["id"]}).json()
    assert post["template_id"] == tpl["id"]

    client.delete(f"/api/templates/{tpl['id']}")
    assert client.get(f"/api/posts/{post['id']}").json()["template_id"] is None
    assert client.get(f"/api/blogs/{blog_id}").json()["default_template_id"] is None


def test_post_and_blog_template_references_are_checked(client):
    blog_id = make_blog(client)
    assert client.post(f"/api/blogs/{blog_id}/posts", json={**POST, "template_id": 999}).status_code == 404
    assert client.put(f"/api/blogs/{blog_id}", json={"default_template_id": 999}).status_code == 404

    tpl = client.get("/api/templates").json()[1]
    post = client.post(f"/api/blogs/{blog_id}/posts", json={**POST, "template_id": tpl["id"]}).json()
    cleared = client.put(f"/api/posts/{post['id']}", json={"template_id": None})
    assert cleared.json()["template_id"] is None


# ----------------------------------------------------------------- programación
def test_post_status_draft_scheduled_published(client):
    blog_id = make_blog(client)
    url = f"/api/blogs/{blog_id}/posts"
    future = iso(utcnow() + timedelta(days=2))
    past = iso(utcnow() - timedelta(days=2))

    scheduled = client.post(url, json={**POST, "slug": "a", "publish_at": future}).json()
    assert scheduled["status"] == "scheduled" and scheduled["publish_at"] == future
    assert client.post(url, json={**POST, "slug": "b", "publish_at": past}).json()["status"] == "published"
    assert client.post(url, json={**POST, "slug": "c"}).json()["status"] == "published"
    assert client.post(url, json={**POST, "slug": "d", "draft": True, "publish_at": future}).json()["status"] == "draft"

    # al quitar la programación vuelve a publicado; al enviar fecha otra vez, programado
    assert client.put(f"/api/posts/{scheduled['id']}", json={"publish_at": None}).json()["status"] == "published"
    assert client.put(f"/api/posts/{scheduled['id']}", json={"publish_at": future}).json()["status"] == "scheduled"


def test_publish_at_with_offset_is_converted_to_utc(client):
    blog_id = make_blog(client)
    when = utcnow() + timedelta(days=3)
    local = (when - timedelta(hours=6)).replace(microsecond=0).isoformat() + "-06:00"  # hora de México
    post = client.post(f"/api/blogs/{blog_id}/posts", json={**POST, "publish_at": local}).json()
    assert post["publish_at"] == iso(when)


class Recorder:
    def __init__(self):
        self.payloads = []

    def build(self, payload):
        self.payloads.append(payload)
        return {"status": "ok"}


def test_build_payload_marks_scheduled_as_draft_and_sends_templates(client):
    recorder = Recorder()
    app.dependency_overrides[get_builder] = lambda: recorder
    try:
        blog_id = make_blog(client)
        tpl = client.get("/api/templates").json()[3]  # oscuro
        client.put(f"/api/blogs/{blog_id}", json={"default_template_id": tpl["id"]})
        url = f"/api/blogs/{blog_id}/posts"
        client.post(url, json={**POST, "slug": "visible"})
        client.post(url, json={**POST, "slug": "futuro", "publish_at": iso(utcnow() + timedelta(days=1))})
        own = client.get("/api/templates").json()[1]  # editorial
        client.post(url, json={**POST, "slug": "propio", "template_id": own["id"]})

        assert client.post("/api/build", json={"blogId": blog_id}).status_code == 200
    finally:
        app.dependency_overrides.pop(get_builder, None)

    payload = recorder.payloads[0]
    posts = {p["slug"]: p for p in payload["posts"]}
    assert posts["visible"]["draft"] is False and posts["visible"]["template"] is None
    assert posts["futuro"]["draft"] is True  # aún no toca publicarlo
    assert posts["propio"]["template"] == "editorial"
    assert payload["blog"]["default_template"] == "oscuro"
    assert {t["slug"] for t in payload["templates"]} == {"oscuro", "editorial"}
    assert payload["templates"][0]["tokens"]["heading_font"] in FONT_STACKS


# ----------------------------------------------------------------- programador
def _schedule(db, builder):
    return ScheduleService(PostRepository(db), BuildRepository(db), make_build_service(db, builder))


def _make_post(client, blog_id, slug, **extra):
    r = client.post(f"/api/blogs/{blog_id}/posts", json={**POST, "slug": slug, **extra})
    assert r.status_code == 201
    return r.json()


def test_scheduler_builds_once_when_time_arrives(client, testing_session):
    blog_id = make_blog(client)
    _make_post(client, blog_id, "futuro", publish_at=iso(utcnow() + timedelta(hours=1)))
    with testing_session() as db:
        service = _schedule(db, MockBuilderClient())
        assert service.run_due() == []  # todavía no es la hora

    # el artículo "vence" hace una hora y nunca se generó
    due = client.put(f"/api/posts/{client.get(f'/api/blogs/{blog_id}/posts').json()[0]['id']}",
                     json={"publish_at": iso(utcnow() - timedelta(hours=1))})
    assert due.json()["status"] == "published"
    with testing_session() as db:
        service = _schedule(db, MockBuilderClient())
        assert service.run_due() == [blog_id]
        assert service.run_due() == []  # ya salió en la generación anterior: no se repite
    assert len(client.get(f"/api/blogs/{blog_id}/builds").json()) == 1


def test_scheduler_ignores_drafts_and_unscheduled(client, testing_session):
    blog_id = make_blog(client)
    _make_post(client, blog_id, "borrador", draft=True, publish_at=iso(utcnow() - timedelta(hours=1)))
    _make_post(client, blog_id, "sin-programar")
    with testing_session() as db:
        assert _schedule(db, MockBuilderClient()).run_due() == []


def test_scheduler_retries_after_failure_with_backoff(client, testing_session):
    blog_id = make_blog(client)
    _make_post(client, blog_id, "vencido", publish_at=iso(utcnow() - timedelta(hours=1)))

    class Failing:
        def build(self, payload):
            raise ExternalServiceError("Builder caído")

    with testing_session() as db:
        assert _schedule(db, Failing()).run_due() == []  # falló, queda registrado
    assert client.get(f"/api/blogs/{blog_id}/builds").json()[0]["status"] == "failed"

    with testing_session() as db:
        service = _schedule(db, MockBuilderClient())
        assert service.run_due() == []  # recién falló: espera
        assert service.run_due(now=utcnow() + timedelta(minutes=11)) == [blog_id]  # reintenta después
