"""Carga el contenido real (artículos, proyectos y landing) en la API del CMS.

Uso (con la API corriendo):
    python scripts/import_content.py --blog-repo RUTA/A/sunsytt.github.io
    python scripts/import_content.py --blog-repo RUTA/A/sunsytt.github.io --dry-run

Es repetible: si el blog, un artículo o un proyecto ya existen, se actualizan en vez de duplicarse.
Solo usa httpx, que ya viene en requirements.txt.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import httpx

SEED = Path(__file__).with_name("seed_data.json")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_scalar(raw: str):
    raw = raw.strip()
    if raw in ("true", "false"):
        return raw == "true"
    if raw.startswith("[") and raw.endswith("]"):
        return [item.strip().strip("\"'") for item in raw[1:-1].split(",") if item.strip()]
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    return raw


def parse_markdown(path: Path) -> tuple[dict, str]:
    """Separa el frontmatter (formato simple clave: valor, como el de tu blog) del cuerpo."""
    text = path.read_text(encoding="utf-8-sig")  # utf-8-sig tolera el BOM de algunos editores de Windows
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
    if not match:
        raise ValueError(f"{path.name}: no tiene frontmatter")
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            meta[key.strip()] = parse_scalar(value)
    return meta, match.group(2).strip("\n") + "\n"


def to_slug(stem: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")


def build_post(path: Path) -> dict:
    meta, body = parse_markdown(path)
    missing = [k for k in ("title", "description", "pubDate", "category") if k not in meta]
    if missing:
        sys.exit(
            f"ERROR: {path.name} no tiene los campos {missing} en su encabezado.\n"
            f"Campos que sí encontré: {list(meta) or 'ninguno'}.\n"
            f"¿Es la carpeta correcta del blog? Cada artículo debe empezar con --- y traer "
            f"title, description, pubDate y category."
        )
    slug = to_slug(path.stem)
    if slug != path.stem:
        print(f"  aviso: '{path.stem}' no es un slug válido; se guardará como '{slug}'")
    if not SLUG_RE.match(slug):
        raise ValueError(f"{path.name}: no se pudo generar un slug válido")
    post = {
        "title": meta["title"],
        "slug": slug,
        "description": meta["description"],
        "body_markdown": body,
        "category": meta["category"],
        "tags": meta.get("tags", []),
        "pub_date": str(meta["pubDate"]),
        "draft": bool(meta.get("draft", False)),
    }
    if meta.get("updatedDate"):
        post["updated_date"] = str(meta["updatedDate"])
    if meta.get("heroImage"):
        post["hero_image_url"] = meta["heroImage"]
    return post


def check(response: httpx.Response, what: str) -> dict | list | None:
    if response.status_code >= 400:
        sys.exit(f"ERROR en {what}: HTTP {response.status_code} -> {response.text}")
    return response.json() if response.content else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--blog-repo", required=True, help="Carpeta del repositorio del blog (la de Astro)")
    parser.add_argument("--api", default="http://localhost:8000", help="URL de la API del CMS")
    parser.add_argument("--dry-run", action="store_true", help="Solo valida y muestra qué se cargaría")
    args = parser.parse_args()

    blog_dir = Path(args.blog_repo) / "src" / "content" / "blog"
    if not blog_dir.is_dir():
        sys.exit(f"No encuentro {blog_dir}. Revisa la ruta de --blog-repo.")

    seed = json.loads(SEED.read_text(encoding="utf-8"))
    posts = [build_post(p) for p in sorted(blog_dir.glob("*.md"))]

    too_long = [p["slug"] for p in posts if len(p["description"]) > 160]
    if too_long:
        sys.exit(f"Estos artículos tienen descripción de más de 160 caracteres: {too_long}")

    print(f"Se cargarán: 1 blog, {len(posts)} artículos, {len(seed['projects'])} proyectos, la landing y las páginas Sobre mí y Contacto.")
    for p in posts:
        print(f"  - {p['slug']} ({p['pub_date']}, {'borrador' if p['draft'] else 'publicado'})")
    if args.dry_run:
        print("Dry-run: no se envió nada.")
        return

    with httpx.Client(base_url=args.api, timeout=30) as api:
        try:
            blogs = check(api.get("/api/blogs"), "listar blogs")
        except httpx.ConnectError:
            sys.exit(f"No se pudo conectar a {args.api}. ¿Está corriendo uvicorn?")

        blog = next((b for b in blogs if b["slug"] == seed["blog"]["slug"]), None)
        if blog is None:
            blog = check(api.post("/api/blogs", json=seed["blog"]), "crear el blog")
            print(f"Blog creado (id {blog['id']}).")
        else:
            print(f"El blog ya existía (id {blog['id']}); se reutiliza.")
        blog_id = blog["id"]

        existing = {p["slug"]: p for p in check(api.get(f"/api/blogs/{blog_id}/posts"), "listar artículos")}
        for post in posts:
            if post["slug"] in existing:
                check(api.put(f"/api/posts/{existing[post['slug']]['id']}", json=post), post["slug"])
                print(f"  actualizado: {post['slug']}")
            else:
                check(api.post(f"/api/blogs/{blog_id}/posts", json=post), post["slug"])
                print(f"  creado: {post['slug']}")

        existing_projects = {
            p["title"]: p for p in check(api.get(f"/api/blogs/{blog_id}/projects"), "listar proyectos")
        }
        for project in seed["projects"]:
            if project["title"] in existing_projects:
                pid = existing_projects[project["title"]]["id"]
                check(api.put(f"/api/projects/{pid}", json=project), project["title"])
                print(f"  proyecto actualizado: {project['title']}")
            else:
                check(api.post(f"/api/blogs/{blog_id}/projects", json=project), project["title"])
                print(f"  proyecto creado: {project['title']}")

        check(api.put(f"/api/blogs/{blog_id}/landing", json=seed["landing"]), "landing")
        print("Landing cargada.")
        check(api.put(f"/api/blogs/{blog_id}/about", json=seed["about"]), "sobre mí")
        print("Página Sobre mí cargada.")
        check(api.put(f"/api/blogs/{blog_id}/contact", json=seed["contact"]), "contacto")
        print("Página Contacto cargada.")

    print(f"Listo. Revisa http://localhost:8000/docs -> GET /api/blogs/{blog_id}/posts")


if __name__ == "__main__":
    main()
