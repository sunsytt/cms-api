"""páginas Sobre mí y Contacto del blog

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "about_pages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "blog_id", sa.Integer(), sa.ForeignKey("blogs.id", ondelete="CASCADE"), nullable=False, unique=True
        ),
        sa.Column("meta_description", sa.String(160), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("intro_paragraphs", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("timeline_title", sa.String(120), nullable=False),
        sa.Column("timeline", sa.JSON(), nullable=False),
        sa.Column("learning_title", sa.String(120), nullable=False),
        sa.Column("learning_now", postgresql.ARRAY(sa.String()), nullable=False),
    )
    op.create_index("ix_about_pages_blog_id", "about_pages", ["blog_id"])

    op.create_table(
        "contact_pages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "blog_id", sa.Integer(), sa.ForeignKey("blogs.id", ondelete="CASCADE"), nullable=False, unique=True
        ),
        sa.Column("meta_description", sa.String(160), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("intro", sa.Text(), nullable=False),
        sa.Column("links_intro", sa.String(200), nullable=False),
        sa.Column("links", sa.JSON(), nullable=False),
    )
    op.create_index("ix_contact_pages_blog_id", "contact_pages", ["blog_id"])


def downgrade() -> None:
    op.drop_table("contact_pages")
    op.drop_table("about_pages")
