"""drop old business tables

Revision ID: 5124ed34c33a
Revises: 1a4fcb776aee
Create Date: 2026-11-27 18:17:13.426535

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5124ed34c33a'
down_revision: Union[str, Sequence[str], None] = '1a4fcb776aee'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.execute("DROP TABLE IF EXISTS products, orders, customers CASCADE")

def downgrade():
    pass