BLOG = {"name": "Frontend Diary", "slug": "frontend-diary", "description": "Apuntes de frontend"}

POST = {
    "title": "Bienvenido a Frontend Diary",
    "slug": "bienvenida",
    "description": "Por qué empecé este blog.",
    "body_markdown": "Primer artículo.",
    "category": "Frontend",
    "tags": ["astro", "blog"],
    "pub_date": "2026-09-21",
    "draft": False,
}

LANDING = {
    "site_title": "Katia · Desarrollo Frontend",
    "hero_title": "Interfaces claras, construidas paso a paso",
    "about_paragraphs": ["Primero", "Segundo"],
    "tech_groups": [
        {"name": "Web", "items": ["React", "Tailwind"]},
        {"name": "Aprendiendo ahora", "is_learning_now": True, "items": ["Kotlin"]},
    ],
    "timeline_entries": [{"date_label": "2025–2026", "title": "Funlish", "description": "Frontend"}],
    "links": [{"label": "GitHub", "url": "https://github.com/sunsytt", "detail": "github.com/sunsytt"}],
}


def make_blog(client) -> int:
    response = client.post("/api/blogs", json=BLOG)
    assert response.status_code == 201
    return response.json()["id"]


def test_blog_crud_and_duplicate_slug(client):
    blog_id = make_blog(client)
    assert client.get(f"/api/blogs/{blog_id}").json()["slug"] == "frontend-diary"
    assert client.post("/api/blogs", json=BLOG).status_code == 409

    updated = client.put(f"/api/blogs/{blog_id}", json={"name": "Otro nombre"})
    assert updated.status_code == 200 and updated.json()["name"] == "Otro nombre"

    assert client.delete(f"/api/blogs/{blog_id}").status_code == 204
    assert client.get(f"/api/blogs/{blog_id}").status_code == 404


def test_post_description_limit_and_slug_rules(client):
    blog_id = make_blog(client)

    too_long = {**POST, "description": "x" * 161}
    assert client.post(f"/api/blogs/{blog_id}/posts", json=too_long).status_code == 422

    bad_slug = {**POST, "slug": "No Es Slug"}
    assert client.post(f"/api/blogs/{blog_id}/posts", json=bad_slug).status_code == 422

    created = client.post(f"/api/blogs/{blog_id}/posts", json=POST)
    assert created.status_code == 201
    assert created.json()["tags"] == ["astro", "blog"]

    assert client.post(f"/api/blogs/{blog_id}/posts", json=POST).status_code == 409
    assert client.post("/api/blogs/999/posts", json=POST).status_code == 404


def test_post_update_and_draft_filter(client):
    blog_id = make_blog(client)
    post_id = client.post(f"/api/blogs/{blog_id}/posts", json=POST).json()["id"]
    client.post(
        f"/api/blogs/{blog_id}/posts", json={**POST, "slug": "borrador", "draft": True}
    )

    assert len(client.get(f"/api/blogs/{blog_id}/posts").json()) == 2
    published = client.get(f"/api/blogs/{blog_id}/posts", params={"include_drafts": False}).json()
    assert [p["slug"] for p in published] == ["bienvenida"]

    # Solo cambia lo enviado; un null en un campo obligatorio se ignora.
    changed = client.put(f"/api/posts/{post_id}", json={"title": "Nuevo título", "category": None})
    assert changed.json()["title"] == "Nuevo título"
    assert changed.json()["category"] == "Frontend"
    assert client.put(f"/api/posts/{post_id}", json={"description": "y" * 161}).status_code == 422


def test_project_crud(client):
    blog_id = make_blog(client)
    project = {
        "title": "Funlish",
        "description": "Plataforma de inglés",
        "technologies": ["React", "Javalin"],
        "featured": True,
    }
    created = client.post(f"/api/blogs/{blog_id}/projects", json=project)
    assert created.status_code == 201
    project_id = created.json()["id"]
    assert client.get(f"/api/blogs/{blog_id}/projects").json()[0]["technologies"] == ["React", "Javalin"]
    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_landing_upsert_replaces_lists(client):
    blog_id = make_blog(client)
    assert client.get(f"/api/blogs/{blog_id}/landing").status_code == 404

    first = client.put(f"/api/blogs/{blog_id}/landing", json=LANDING)
    assert first.status_code == 200
    body = first.json()
    assert body["tech_groups"][0] == {"name": "Web", "is_learning_now": False, "items": ["React", "Tailwind"]}
    assert body["tech_groups"][1]["is_learning_now"] is True
    assert body["timeline_entries"][0]["date_label"] == "2025–2026"

    # Segundo PUT: la lista anterior se reemplaza, no se acumula.
    second = client.put(
        f"/api/blogs/{blog_id}/landing",
        json={**LANDING, "tech_groups": [{"name": "Solo uno", "items": ["Astro"]}], "links": []},
    )
    assert second.json()["id"] == body["id"]
    assert [g["name"] for g in second.json()["tech_groups"]] == ["Solo uno"]
    assert second.json()["links"] == []

    assert client.delete(f"/api/blogs/{blog_id}/landing").status_code == 204


def test_build_with_mock_builder_records_result(client):
    blog_id = make_blog(client)
    client.post(f"/api/blogs/{blog_id}/posts", json=POST)
    client.post(f"/api/blogs/{blog_id}/posts", json={**POST, "slug": "borrador", "draft": True})
    client.put(f"/api/blogs/{blog_id}/landing", json=LANDING)

    response = client.post("/api/build", json={"blogId": blog_id})
    assert response.status_code == 202
    assert response.json()["blogId"] == blog_id
    # La generación corre en segundo plano; se consulta hasta que termine.
    build = client.get(f"/api/build/{response.json()['id']}").json()
    assert build["status"] == "success"
    assert build["result"]["publishedPosts"] == 1

    assert client.get(f"/api/build/{build['id']}").json()["status"] == "success"
    assert len(client.get(f"/api/blogs/{blog_id}/builds").json()) == 1
    assert client.post("/api/build", json={"blogId": 999}).status_code == 404

def test_build_failure_is_recorded(client, failing_builder):
    blog_id = make_blog(client)
    response = client.post("/api/build", json={"blogId": blog_id})
    assert response.status_code == 202

    builds = client.get(f"/api/blogs/{blog_id}/builds").json()
    assert builds[0]["status"] == "failed"
    assert builds[0]["error"] == "Builder caído"


def test_metrics_with_mock_client(client):
    blog_id = make_blog(client)
    response = client.get(f"/api/metrics/{blog_id}")
    assert response.status_code == 200
    body = response.json()
    assert {"blogId", "visitas", "visitantesUnicos", "dias", "porDia", "topArticulos", "referidores", "simulado"} <= set(body)
    assert body["simulado"] is True and len(body["porDia"]) == 30
    assert len(client.get(f"/api/metrics/{blog_id}?days=7").json()["porDia"]) == 7
    assert client.get(f"/api/metrics/{blog_id}?days=0").status_code == 422    
    assert client.get("/api/metrics/999").status_code == 404

def test_graphql_metrics_client_sends_key_and_parses(monkeypatch):
    import httpx

    from app.clients.metrics_client import GraphQLMetricsClient

    seen = {}

    def fake_post(url, json, headers, timeout):
        seen.update(url=url, vars=json["variables"], headers=headers)
        return httpx.Response(200, json={"data": {"metricas": {"visitas": 5}}}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    data = GraphQLMetricsClient("http://m/graphql", 5, "k").get_metrics(2, 14)
    assert data == {"visitas": 5}
    assert seen["vars"] == {"blogId": 2, "dias": 14} and seen["headers"] == {"X-API-Key": "k"}


def test_build_payload_includes_metrics_script_when_configured(client):
    from app.config import get_settings
    from app.dependencies import get_builder
    from app.main import app

    received = {}

    class Capture:
        def build(self, payload):
            received.update(payload)
            return {"status": "ok"}

        def download(self, path):
            return b""

    settings = get_settings()
    app.dependency_overrides[get_builder] = lambda: Capture()
    try:
        blog_id = make_blog(client)
        client.post("/api/build", json={"blogId": blog_id})
        assert received["blog"]["metrics_script_url"] is None
        settings.metrics_public_url = "https://metricas.example.com/"
        client.post("/api/build", json={"blogId": blog_id})
        assert received["blog"]["metrics_script_url"] == "https://metricas.example.com/beacon.js"
    finally:
        settings.metrics_public_url = ""
        app.dependency_overrides.pop(get_builder, None)    


ABOUT = {
    "meta_description": "Katia, estudiante de la UPChiapas.",
    "intro_paragraphs": ["Primero", "Segundo"],
    "timeline": [
        {"date_label": "2025", "title": "Estructura de Datos", "description": "Java"},
        {"date_label": "2025–2026", "title": "Funlish", "description": "Frontend"},
    ],
    "learning_now": ["Kotlin", "Retrofit"],
}
CONTACT = {
    "meta_description": "Ponte en contacto.",
    "intro": "Escríbeme.",
    "links_intro": "O escríbeme directamente por:",
    "links": [
        {"label": "GitHub", "url": "https://github.com/sunsytt"},
        {"label": "Email", "url": "mailto:a@b.com"},
    ],
}


def test_about_upsert_replaces_lists_and_applies_defaults(client):
    blog_id = make_blog(client)
    assert client.get(f"/api/blogs/{blog_id}/about").status_code == 404
    assert client.put("/api/blogs/999/about", json=ABOUT).status_code == 404

    first = client.put(f"/api/blogs/{blog_id}/about", json=ABOUT)
    assert first.status_code == 200
    body = first.json()
    assert body["title"] == "Sobre mí" and body["timeline_title"] == "Línea de tiempo"
    assert body["learning_title"] == "Aprendiendo ahora"
    assert [e["date_label"] for e in body["timeline"]] == ["2025", "2025–2026"]

    second = client.put(
        f"/api/blogs/{blog_id}/about", json={**ABOUT, "timeline": [], "learning_now": ["Astro"]}
    )
    assert second.json()["id"] == body["id"]
    assert second.json()["timeline"] == [] and second.json()["learning_now"] == ["Astro"]

    assert client.put(f"/api/blogs/{blog_id}/about", json={**ABOUT, "meta_description": "x" * 161}).status_code == 422
    assert client.delete(f"/api/blogs/{blog_id}/about").status_code == 204
    assert client.get(f"/api/blogs/{blog_id}/about").status_code == 404


def test_contact_upsert_and_validation(client):
    blog_id = make_blog(client)
    assert client.get(f"/api/blogs/{blog_id}/contact").status_code == 404

    created = client.put(f"/api/blogs/{blog_id}/contact", json=CONTACT)
    assert created.status_code == 200
    assert [link["label"] for link in created.json()["links"]] == ["GitHub", "Email"]
    assert created.json()["title"] == "Contacto"

    replaced = client.put(f"/api/blogs/{blog_id}/contact", json={**CONTACT, "links": []})
    assert replaced.json()["links"] == [] and replaced.json()["id"] == created.json()["id"]

    bad_link = {**CONTACT, "links": [{"label": "", "url": "x"}]}
    assert client.put(f"/api/blogs/{blog_id}/contact", json=bad_link).status_code == 422
    assert client.delete(f"/api/blogs/{blog_id}/contact").status_code == 204


def test_build_payload_includes_about_and_contact(client):
    from app.dependencies import get_builder
    from app.main import app

    received: dict = {}

    class CapturingBuilder:
        def build(self, payload: dict) -> dict:
            received.update(payload)
            return {"status": "ok"}

    blog_id = make_blog(client)
    app.dependency_overrides[get_builder] = lambda: CapturingBuilder()
    try:
        client.post("/api/build", json={"blogId": blog_id})
        assert received["about"] is None and received["contact"] is None  # aún no existen

        client.put(f"/api/blogs/{blog_id}/about", json=ABOUT)
        client.put(f"/api/blogs/{blog_id}/contact", json=CONTACT)
        client.post("/api/build", json={"blogId": blog_id})
    finally:
        app.dependency_overrides.pop(get_builder, None)

    assert received["about"]["timeline"][1]["title"] == "Funlish"
    assert received["about"]["learning_now"] == ["Kotlin", "Retrofit"]
    assert received["contact"]["links"][0]["url"] == "https://github.com/sunsytt"

def test_build_conflict_when_one_is_running(client, testing_session):
    from app.models.entities import Build

    blog_id = make_blog(client)
    with testing_session() as db:
        db.add(Build(blog_id=blog_id, status="running"))
        db.commit()
    assert client.post("/api/build", json={"blogId": blog_id}).status_code == 409


def test_stale_running_build_is_replaced(client, testing_session):
    from datetime import datetime, timedelta, timezone

    from app.models.entities import Build

    blog_id = make_blog(client)
    with testing_session() as db:
        db.add(Build(blog_id=blog_id, status="running",
                     requested_at=datetime.now(timezone.utc) - timedelta(hours=2)))
        db.commit()
    assert client.post("/api/build", json={"blogId": blog_id}).status_code == 202
    statuses = sorted(b["status"] for b in client.get(f"/api/blogs/{blog_id}/builds").json())
    assert statuses == ["failed", "success"]


def test_download_goes_through_cms(client):
    from app.dependencies import get_builder
    from app.main import app

    class Fake:
        def build(self, payload):
            return {"blog": {"zipUrl": "http://builder.internal/artifacts/b1/blog.zip"}}

        def download(self, path):
            assert path == "/artifacts/b1/blog.zip"
            return b"ZIPDATA"

    app.dependency_overrides[get_builder] = lambda: Fake()
    try:
        blog_id = make_blog(client)
        build_id = client.post("/api/build", json={"blogId": blog_id}).json()["id"]
        result = client.get(f"/api/build/{build_id}").json()["result"]
        assert result["blog"]["zipUrl"] == f"/api/build/{build_id}/download/blog"
        res = client.get(result["blog"]["zipUrl"])
        assert res.status_code == 200 and res.content == b"ZIPDATA"
        assert client.get(f"/api/build/{build_id}/download/landing").status_code == 404
    finally:
        app.dependency_overrides.pop(get_builder, None)


def test_cors_origins_parsed():
    from app.config import Settings

    assert Settings(cors_origins="https://a.vercel.app, https://b.com").cors_list == ["https://a.vercel.app", "https://b.com"]