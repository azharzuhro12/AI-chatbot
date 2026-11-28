"""Initial enterprise AI chatbot schema (15 normalized tables)

Revision ID: 0001_initial
Revises: 
Create Date: 2026-11-27 20:10:00

"""
from typing import Sequence, Union
from alembic import op
from app.core.database import Base
from app.models import entities  # noqa: F401

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)

