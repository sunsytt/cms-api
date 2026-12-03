"""plantillas de diseño, tema por artículo y publicación programada

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("tokens", sa.JSON(), nullable=False),
        sa.Column("blocks", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.add_column(
        "blogs",
        sa.Column("default_template_id", sa.Integer(), sa.ForeignKey("templates.id", ondelete="SET NULL")),
    )
    op.add_column(
        "posts", sa.Column("template_id", sa.Integer(), sa.ForeignKey("templates.id", ondelete="SET NULL"))
    )
    op.add_column("posts", sa.Column("publish_at", sa.DateTime()))


def downgrade() -> None:
    op.drop_column("posts", "publish_at")
    op.drop_column("posts", "template_id")
    op.drop_column("blogs", "default_template_id")
    op.drop_table("templates")
