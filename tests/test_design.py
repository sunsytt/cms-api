import base64
import io
import json
import zipfile

import httpx
import pytest

from app.clients.github_client import HttpGitHubClient
from app.dependencies import get_builder, get_github
from app.exceptions import ConflictError
from app.main import app
from app.services.publish_service import pages_url, read_site_zip


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


# ---------------------------------------------------------------- lectura del zip
def test_read_site_zip_returns_files_and_requires_index():
    files = read_site_zip(make_zip({"index.html": b"<h1>x</h1>", "_astro/a.css": b"a{}"}))
    assert set(files) == {"index.html", "_astro/a.css"}
    with pytest.raises(ConflictError):
        read_site_zip(make_zip({"otro.html": b"x"}))


@pytest.mark.parametrize("name", ["../fuera.txt", "/abs.txt", "a/../../b.txt", ".git/config"])
def test_read_site_zip_rejects_unsafe_paths(name):
    with pytest.raises(ConflictError):
        read_site_zip(make_zip({"index.html": b"x", name: b"x"}))


def test_pages_url_for_user_and_project_sites():
    assert pages_url("sunsytt/sunsytt.github.io") == "https://sunsytt.github.io/"
    assert pages_url("sunsytt/mi-blog") == "https://sunsytt.github.io/mi-blog/"


# ---------------------------------------------------------------- cliente HTTP (GitHub simulado)
class FakeGitHub:
    """Simula las rutas de la API Git Data que usa el cliente."""

    def __init__(self, branch_exists=True, cname=None, fail_status=None):
        self.calls, self.blobs, self.tree, self.commit_body = [], {}, None, None
        self.branch_exists, self.cname, self.fail_status = branch_exists, cname, fail_status

    def handler(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path, request.method
        self.calls.append((method, path))
        if self.fail_status:
            return httpx.Response(self.fail_status, json={"message": "x"})
        if method == "GET" and "/git/ref/heads/" in path:
            if not self.branch_exists:
                return httpx.Response(404, json={})
            return httpx.Response(200, json={"object": {"sha": "padre"}})
        if method == "GET" and path.endswith("/contents/CNAME"):
            if self.cname is None:
                return httpx.Response(404, json={})
            return httpx.Response(200, json={"content": base64.b64encode(self.cname).decode()})
        if method == "POST" and path.endswith("/git/blobs"):
            sha = f"blob{len(self.blobs)}"
            self.blobs[sha] = base64.b64decode(json.loads(request.content)["content"])
            return httpx.Response(201, json={"sha": sha})
        if method == "POST" and path.endswith("/git/trees"):
            self.tree = json.loads(request.content)["tree"]
            return httpx.Response(201, json={"sha": "arbol"})
        if method == "POST" and path.endswith("/git/commits"):
            self.commit_body = json.loads(request.content)
            return httpx.Response(201, json={"sha": "commit1"})
        if method in ("PATCH", "POST") and "/git/refs" in path:
            return httpx.Response(200 if method == "PATCH" else 201, json={})
        return httpx.Response(500, json={"message": f"ruta inesperada {method} {path}"})


def client_for(fake: FakeGitHub) -> HttpGitHubClient:
    return HttpGitHubClient("ghp_SECRETO", transport=httpx.MockTransport(fake.handler))


def paths_in_tree(fake):
    return {item["path"]: fake.blobs[item["sha"]] for item in fake.tree}


def test_publish_replaces_tree_adds_nojekyll_and_keeps_cname():
    fake = FakeGitHub(cname=b"midominio.com")
    out = client_for(fake).publish("u/r", "main", {"index.html": b"hola", "_astro/a.css": b"a"}, "msg")
    tree = paths_in_tree(fake)
    assert tree["index.html"] == b"hola" and tree["_astro/a.css"] == b"a"
    assert tree[".nojekyll"] == b"\n" and tree["CNAME"] == b"midominio.com"
    assert fake.commit_body["parents"] == ["padre"] and "base_tree" not in json.dumps(fake.tree)
    assert ("PATCH", "/repos/u/r/git/refs/heads/main") in fake.calls
    assert out == {"commit": "commit1", "files": 4}


def test_publish_does_not_overwrite_cname_from_the_site_and_creates_missing_branch():
    fake = FakeGitHub(branch_exists=False, cname=b"viejo.com")
    client_for(fake).publish("u/r", "gh-pages", {"index.html": b"x", "CNAME": b"nuevo.com"}, "m")
    assert paths_in_tree(fake)["CNAME"] == b"nuevo.com"
    assert fake.commit_body["parents"] == []
    assert ("POST", "/repos/u/r/git/refs") in fake.calls
    assert not any(p.endswith("/contents/CNAME") for _, p in fake.calls)


@pytest.mark.parametrize("status", [401, 404, 409])
def test_publish_turns_github_errors_into_clear_messages(status):
    from app.exceptions import ExternalServiceError

    with pytest.raises(ExternalServiceError) as err:
        client_for(FakeGitHub(fail_status=status)).publish("u/r", "main", {"index.html": b"x"}, "m")
    assert str(status) in err.value.message and "ghp_SECRETO" not in err.value.message


# ---------------------------------------------------------------- endpoint
class ZipBuilder:
    def build(self, payload):
        return {"status": "ok", "blog": {"zipUrl": "http://b/artifacts/1/blog.zip"},
                "landing": {"zipUrl": "http://b/artifacts/1/landing.zip"}, "warnings": []}

    def download(self, path):
        return make_zip({"index.html": b"<h1>hola</h1>"})


class RecordingGitHub:
    def __init__(self):
        self.calls = []

    def publish(self, repo, branch, files, message):
        self.calls.append((repo, branch, sorted(files), message))
        return {"commit": "abc123", "files": len(files) + 1}


@pytest.fixture()
def publishing(client):
    github = RecordingGitHub()
    app.dependency_overrides[get_builder] = lambda: ZipBuilder()
    app.dependency_overrides[get_github] = lambda: github
    yield github
    app.dependency_overrides.pop(get_builder, None)
    app.dependency_overrides.pop(get_github, None)


def new_build(client, **blog_fields):
    blog = client.post("/api/blogs", json={"name": "Diary", "slug": "diary", **blog_fields}).json()
    build = client.post("/api/build", json={"blogId": blog["id"]}).json()
    return blog, build["id"]


def test_publish_endpoint_pushes_to_the_configured_repo_and_records_it(client, publishing):
    blog, build_id = new_build(client, blog_repo="sunsytt/sunsytt.github.io", publish_branch="main")
    response = client.post(f"/api/build/{build_id}/publish/blog")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["url"] == "https://sunsytt.github.io/" and body["commit"] == "abc123"
    assert publishing.calls == [("sunsytt/sunsytt.github.io", "main", ["index.html"],
                                 f"Publicado desde el CMS (generación #{build_id})")]
    saved = client.get(f"/api/build/{build_id}").json()
    assert saved["result"]["published"]["blog"]["commit"] == "abc123"
    assert saved["result"]["blog"]["builderPath"]  # lo anterior del resultado se conserva


def test_publish_requires_repo_and_valid_kind(client, publishing):
    _, build_id = new_build(client)  # sin repositorios
    assert client.post(f"/api/build/{build_id}/publish/blog").status_code == 409
    assert client.post(f"/api/build/{build_id}/publish/landing").status_code == 409
    assert client.post(f"/api/build/{build_id}/publish/otro").status_code == 404
    assert client.post("/api/build/9999/publish/blog").status_code == 404
    assert publishing.calls == []


def test_blog_repo_fields_are_validated_and_can_be_cleared(client):
    blog = client.post("/api/blogs", json={"name": "D", "slug": "d"}).json()
    assert blog["publish_branch"] == "main" and blog["blog_repo"] is None
    url = f"/api/blogs/{blog['id']}"
    assert client.put(url, json={"blog_repo": "sin-barra"}).status_code == 422
    assert client.put(url, json={"blog_repo": "u/r;rm -rf"}).status_code == 422
    assert client.put(url, json={"publish_branch": "a..b"}).status_code == 422
    ok = client.put(url, json={"blog_repo": "u/r", "landing_repo": "u/l", "publish_branch": "gh-pages"})
    assert ok.status_code == 200 and ok.json()["landing_repo"] == "u/l"
    assert client.put(url, json={"blog_repo": None}).json()["blog_repo"] is None


# ---------------------------------------------------------------- programador + GitHub
def _scheduled_service(db, github):
    from app.dependencies import make_build_service
    from app.repositories.blog_repository import BlogRepository
    from app.repositories.build_repository import BuildRepository
    from app.repositories.post_repository import PostRepository
    from app.services.publish_service import PublishService
    from app.services.schedule_service import ScheduleService

    build_service = make_build_service(db, ZipBuilder())
    publisher = PublishService(BlogRepository(db), BuildRepository(db), build_service, github)
    return ScheduleService(PostRepository(db), BuildRepository(db), build_service, publisher)


def _due_post(client, blog_id):
    from datetime import datetime, timedelta, timezone

    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    post = {"title": "T", "slug": "t", "description": "d", "category": "C", "pub_date": "2026-09-21",
            "body_markdown": "x", "publish_at": past}
    assert client.post(f"/api/blogs/{blog_id}/posts", json=post).status_code == 201


def test_scheduler_publishes_to_github_only_what_has_a_repo(client, testing_session):
    blog = client.post("/api/blogs", json={"name": "D", "slug": "d", "blog_repo": "u/blog"}).json()
    _due_post(client, blog["id"])
    github = RecordingGitHub()
    with testing_session() as db:
        assert _scheduled_service(db, github).run_due() == [blog["id"]]
    assert [c[0] for c in github.calls] == ["u/blog"]  # la landing no tiene repo: se omite sin error


def test_scheduler_keeps_the_build_if_github_fails(client, testing_session):
    from app.exceptions import ExternalServiceError

    class BrokenGitHub:
        def publish(self, *args):
            raise ExternalServiceError("GitHub respondió 401")

    blog = client.post("/api/blogs", json={"name": "D", "slug": "d", "blog_repo": "u/blog"}).json()
    _due_post(client, blog["id"])
    with testing_session() as db:
        assert _scheduled_service(db, BrokenGitHub()).run_due() == [blog["id"]]
    builds = client.get(f"/api/blogs/{blog['id']}/builds").json()
    assert builds[0]["status"] == "success" and "published" not in builds[0]["result"]