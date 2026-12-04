"""repositorios de GitHub Pages por blog

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-04
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("blogs", sa.Column("blog_repo", sa.String(140)))
    op.add_column("blogs", sa.Column("landing_repo", sa.String(140)))
    op.add_column("blogs", sa.Column("publish_branch", sa.String(80), nullable=False, server_default="main"))


def downgrade() -> None:
    op.drop_column("blogs", "publish_branch")
    op.drop_column("blogs", "landing_repo")
    op.drop_column("blogs", "blog_repo")