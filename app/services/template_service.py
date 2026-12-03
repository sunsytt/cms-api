import re
import unicodedata

from sqlalchemy.exc import IntegrityError

from app.exceptions import ConflictError, NotFoundError
from app.models.builtin_templates import BUILTIN_TEMPLATES
from app.models.entities import Template
from app.models.schemas import BLOCK_LABELS, FONT_STACKS, TemplateCreate, TemplateOptions, TemplateUpdate
from app.repositories.template_repository import TemplateRepository

_BUILTIN_LOCKED = "Las plantillas incluidas no se pueden modificar ni borrar: duplícala y edita la copia"

LIMITS = {
    "base_size": {"min": 14, "max": 22, "step": 1},
    "line_height": {"min": 1.3, "max": 2.2, "step": 0.05},
    "content_width": {"min": 50, "max": 90, "step": 1},
    "radius": {"min": 0, "max": 32, "step": 1},
}


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:70] or "plantilla"


class TemplateService:
    def __init__(self, templates: TemplateRepository):
        self.templates = templates

    def ensure_builtins(self) -> None:
        """Crea (o deja al día) las plantillas incluidas. Es seguro llamarlo muchas veces."""
        for item in BUILTIN_TEMPLATES:
            current = self.templates.get_by_slug(item["slug"])
            if current is None:
                self.templates.add(Template(is_builtin=True, **item))
            elif current.is_builtin and any(getattr(current, k) != item[k] for k in item):
                for key, value in item.items():
                    setattr(current, key, value)
                self.templates.save(current)

    def options(self) -> TemplateOptions:
        return TemplateOptions(
            fonts=[{"name": name, "stack": stack} for name, stack in FONT_STACKS.items()],
            blocks=[{"key": key, "label": label} for key, label in BLOCK_LABELS.items()],
            limits=LIMITS,
        )

    def list(self) -> list[Template]:
        self.ensure_builtins()
        return self.templates.list_all()

    def get(self, template_id: int) -> Template:
        self.ensure_builtins()
        template = self.templates.get(template_id)
        if template is None:
            raise NotFoundError(f"La plantilla {template_id} no existe")
        return template

    def create(self, data: TemplateCreate) -> Template:
        self.ensure_builtins()
        slug = data.slug or self._unique_slug(data.name)
        if self.templates.get_by_slug(slug):
            raise ConflictError("Ya existe una plantilla con ese slug")
        try:
            return self.templates.add(
                Template(
                    slug=slug,
                    name=data.name,
                    description=data.description,
                    is_builtin=False,
                    tokens=data.tokens.model_dump(),
                    blocks=data.blocks.model_dump(),
                )
            )
        except IntegrityError as exc:
            raise ConflictError("Ya existe una plantilla con ese slug") from exc

    def update(self, template_id: int, data: TemplateUpdate) -> Template:
        template = self.get(template_id)
        if template.is_builtin:
            raise ConflictError(_BUILTIN_LOCKED)
        if data.name is not None:
            template.name = data.name
        if data.description is not None:
            template.description = data.description
        if data.tokens is not None:
            template.tokens = data.tokens.model_dump()
        if data.blocks is not None:
            template.blocks = data.blocks.model_dump()
        return self.templates.save(template)

    def delete(self, template_id: int) -> None:
        template = self.get(template_id)
        if template.is_builtin:
            raise ConflictError(_BUILTIN_LOCKED)
        self.templates.detach(template.id)  # los artículos y blogs que la usaban vuelven a la predeterminada
        self.templates.delete(template)

    def _unique_slug(self, name: str) -> str:
        base = slugify(name)
        slug, n = base, 2
        while self.templates.get_by_slug(slug):
            slug = f"{base}-{n}"
            n += 1
        return slug
