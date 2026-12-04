"""Capa MODELS (parte 2): esquemas Pydantic de entrada y salida de la API."""
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_serializer, field_validator

from app.models.timeutil import to_iso_z, to_naive_utc, utcnow

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
HEX_PATTERN = r"^#[0-9A-Fa-f]{6}$"
REPO_PATTERN = r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"  # usuario/repositorio
BRANCH_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]*(?:[./][A-Za-z0-9_-]+)*$"  # sin "..", "//" ni espacios

# Tipografías permitidas en las plantillas (nombre -> pila CSS). Solo estas: el Builder escribe
# estos valores en CSS, así que nada que venga libre del usuario debe llegar ahí.
FONT_STACKS = {
    "Poppins": "'Poppins', system-ui, sans-serif",
    "Inter": "'Inter', system-ui, sans-serif",
    "Lora": "'Lora', Georgia, serif",
    "Merriweather": "'Merriweather', Georgia, serif",
    "Playfair Display": "'Playfair Display', Georgia, serif",
    "Georgia": "Georgia, 'Times New Roman', serif",
    "Sistema": "system-ui, -apple-system, 'Segoe UI', sans-serif",
}
FontName = Literal["Poppins", "Inter", "Lora", "Merriweather", "Playfair Display", "Georgia", "Sistema"]
BLOCK_LABELS = {"nota": "Nota", "consejo": "Consejo", "advertencia": "Advertencia", "cita": "Cita destacada"}


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


# --------------------------------------------------------------------- Blogs
class BlogBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    description: str = ""
    site_url: str | None = Field(default=None, max_length=255)
    design: Literal["base", "journal"] = "base"
    blog_repo: str | None = Field(default=None, pattern=REPO_PATTERN, max_length=140)
    landing_repo: str | None = Field(default=None, pattern=REPO_PATTERN, max_length=140)
    publish_branch: str = Field(default="main", pattern=BRANCH_PATTERN, max_length=80)

class BlogCreate(BlogBase):
    pass


class BlogUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=120)
    description: str | None = None
    site_url: str | None = Field(default=None, max_length=255)
    default_template_id: int | None = None
    design: Literal["base", "journal"] | None = None
    blog_repo: str | None = Field(default=None, pattern=REPO_PATTERN, max_length=140)
    landing_repo: str | None = Field(default=None, pattern=REPO_PATTERN, max_length=140)
    publish_branch: str | None = Field(default=None, pattern=BRANCH_PATTERN, max_length=80)


class BlogRead(BlogBase, ORMModel):
    id: int
    default_template_id: int | None = None
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------- Posts
class PostBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    slug: str = Field(pattern=SLUG_PATTERN, max_length=200)
    # Mismo límite que el schema de Zod del blog: si se pasa, astro build falla.
    description: str = Field(max_length=160)
    body_markdown: str = ""
    hero_image_url: str | None = Field(default=None, max_length=500)
    category: str = Field(min_length=1, max_length=80)
    tags: list[str] = Field(default_factory=list)
    pub_date: date
    updated_date: date | None = None
    draft: bool = False
    template_id: int | None = None  # None = la plantilla predeterminada del sitio
    publish_at: datetime | None = None  # programación; se guarda en UTC

    @field_validator("publish_at")
    @classmethod
    def _publish_at_utc(cls, value: datetime | None) -> datetime | None:
        return to_naive_utc(value)


class PostCreate(PostBase):
    pass


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=200)
    description: str | None = Field(default=None, max_length=160)
    body_markdown: str | None = None
    hero_image_url: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    tags: list[str] | None = None
    pub_date: date | None = None
    updated_date: date | None = None
    draft: bool | None = None
    template_id: int | None = None
    publish_at: datetime | None = None

    @field_validator("publish_at")
    @classmethod
    def _publish_at_utc(cls, value: datetime | None) -> datetime | None:
        return to_naive_utc(value)


class PostRead(PostBase, ORMModel):
    id: int
    blog_id: int

    @computed_field  # type: ignore[prop-decorator]
    @property
    def status(self) -> Literal["draft", "scheduled", "published"]:
        if self.draft:
            return "draft"
        if self.publish_at is not None and self.publish_at > utcnow():
            return "scheduled"
        return "published"

    @field_serializer("publish_at")
    def _serialize_publish_at(self, value: datetime | None) -> str | None:
        return to_iso_z(value)


# ------------------------------------------------------------------ Projects
class ProjectBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str
    image_url: str | None = Field(default=None, max_length=500)
    technologies: list[str] = Field(default_factory=list)
    role: str = ""
    learnings: str = ""
    repo_url: str | None = Field(default=None, max_length=500)
    featured: bool = False
    position: int = 0


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = Field(default=None, max_length=500)
    technologies: list[str] | None = None
    role: str | None = None
    learnings: str | None = None
    repo_url: str | None = Field(default=None, max_length=500)
    featured: bool | None = None
    position: int | None = None


class ProjectRead(ProjectBase, ORMModel):
    id: int
    blog_id: int


# ------------------------------------------------------------------- Landing
class TechGroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    is_learning_now: bool = False
    items: list[str] = Field(default_factory=list)  # el orden de la lista define la posición


class TimelineEntryIn(BaseModel):
    date_label: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""


class LinkIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=500)
    detail: str | None = Field(default=None, max_length=200)


class LandingUpsert(BaseModel):
    """Se envía la landing completa; el CMS reemplaza sus listas internas."""

    site_title: str = Field(min_length=1, max_length=200)
    meta_description: str = Field(default="", max_length=300)
    hero_title: str = Field(min_length=1, max_length=300)
    hero_text: str = ""
    hero_primary_label: str = Field(default="", max_length=80)
    hero_secondary_label: str = Field(default="", max_length=80)
    about_title: str = Field(default="Sobre mí", max_length=120)
    about_paragraphs: list[str] = Field(default_factory=list)
    contact_title: str = Field(default="Contacto", max_length=120)
    contact_text: str = ""
    footer_text: str = Field(default="", max_length=300)
    tech_groups: list[TechGroupIn] = Field(default_factory=list)
    timeline_entries: list[TimelineEntryIn] = Field(default_factory=list)
    links: list[LinkIn] = Field(default_factory=list)


class TechGroupRead(ORMModel):
    name: str
    is_learning_now: bool
    items: list[str]

    @field_validator("items", mode="before")
    @classmethod
    def _items_to_labels(cls, value: Any) -> Any:
        return [item if isinstance(item, str) else item.label for item in value]


class TimelineEntryRead(TimelineEntryIn, ORMModel):
    pass


class LinkRead(LinkIn, ORMModel):
    pass


class LandingRead(ORMModel):
    id: int
    blog_id: int
    site_title: str
    meta_description: str
    hero_title: str
    hero_text: str
    hero_primary_label: str
    hero_secondary_label: str
    about_title: str
    about_paragraphs: list[str]
    contact_title: str
    contact_text: str
    footer_text: str
    tech_groups: list[TechGroupRead]
    timeline_entries: list[TimelineEntryRead]
    links: list[LinkRead]


# --------------------------------------------------- Sobre mí y Contacto
class AboutUpsert(BaseModel):
    """Se envía la página completa; el CMS reemplaza sus listas."""

    meta_description: str = Field(default="", max_length=160)
    title: str = Field(default="Sobre mí", min_length=1, max_length=120)
    intro_paragraphs: list[str] = Field(default_factory=list)
    timeline_title: str = Field(default="Línea de tiempo", max_length=120)
    timeline: list[TimelineEntryIn] = Field(default_factory=list)
    learning_title: str = Field(default="Aprendiendo ahora", max_length=120)
    learning_now: list[str] = Field(default_factory=list)


class AboutRead(AboutUpsert, ORMModel):
    id: int
    blog_id: int


class ContactLinkIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=500)


class ContactUpsert(BaseModel):
    meta_description: str = Field(default="", max_length=160)
    title: str = Field(default="Contacto", min_length=1, max_length=120)
    intro: str = ""
    links_intro: str = Field(default="", max_length=200)
    links: list[ContactLinkIn] = Field(default_factory=list)


class ContactRead(ContactUpsert, ORMModel):
    id: int
    blog_id: int


# -------------------------------------------------------------------- Builds
class BuildRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    blog_id: int = Field(alias="blogId")


class BuildRead(ORMModel):
    id: int
    blog_id: int = Field(serialization_alias="blogId")
    status: str
    requested_at: datetime
    finished_at: datetime | None = None
    result: dict | None = None
    error: str | None = None


# ------------------------------------------------------------------ Métricas
class MetricsDay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fecha: str
    visitas: int
    visitantes_unicos: int = Field(alias="visitantesUnicos", serialization_alias="visitantesUnicos")


class MetricsPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ruta: str
    visitas: int
    visitantes_unicos: int = Field(alias="visitantesUnicos", serialization_alias="visitantesUnicos")


class MetricsReferrer(BaseModel):
    origen: str
    visitas: int


class MetricsRead(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    blog_id: int = Field(serialization_alias="blogId")
    dias: int = 30
    visitas: int
    visitantes_unicos: int = Field(alias="visitantesUnicos", serialization_alias="visitantesUnicos")
    por_dia: list[MetricsDay] = Field(default_factory=list, alias="porDia", serialization_alias="porDia")
    top_articulos: list[MetricsPage] = Field(default_factory=list, alias="topArticulos", serialization_alias="topArticulos")
    referidores: list[MetricsReferrer] = Field(default_factory=list)
    simulado: bool = False  # true = datos de relleno (USE_MOCKS), no son analíticas reales

# ----------------------------------------------------------------- Plantillas
class BlockStyle(BaseModel):
    bg: str = Field(pattern=HEX_PATTERN)
    border: str = Field(pattern=HEX_PATTERN)


class TemplateBlocks(BaseModel):
    nota: BlockStyle
    consejo: BlockStyle
    advertencia: BlockStyle
    cita: BlockStyle


class TemplateTokens(BaseModel):
    background: str = Field(pattern=HEX_PATTERN)
    surface: str = Field(pattern=HEX_PATTERN)
    text: str = Field(pattern=HEX_PATTERN)
    muted: str = Field(pattern=HEX_PATTERN)
    accent: str = Field(pattern=HEX_PATTERN)
    link: str = Field(pattern=HEX_PATTERN)
    border: str = Field(pattern=HEX_PATTERN)
    heading_font: FontName
    body_font: FontName
    base_size: int = Field(ge=14, le=22)  # px
    line_height: float = Field(ge=1.3, le=2.2)
    content_width: int = Field(ge=50, le=90)  # caracteres (ch)
    radius: int = Field(ge=0, le=32)  # px


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=80)
    description: str = Field(default="", max_length=300)
    tokens: TemplateTokens
    blocks: TemplateBlocks


class TemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=300)
    tokens: TemplateTokens | None = None
    blocks: TemplateBlocks | None = None


class TemplateRead(ORMModel):
    id: int
    slug: str
    name: str
    description: str
    is_builtin: bool
    tokens: TemplateTokens
    blocks: TemplateBlocks


class TemplateOptions(BaseModel):
    """Lo que el panel necesita para armar el editor de plantillas (una sola fuente de verdad)."""

    fonts: list[dict[str, str]]
    blocks: list[dict[str, str]]
    limits: dict[str, dict[str, float]]
