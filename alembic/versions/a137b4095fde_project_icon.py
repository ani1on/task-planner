"""Store the project icon for all members."""

import sqlalchemy as sa
from alembic import op

revision = "a137b4095fde"
down_revision = "f1a2b3c4d5e6"


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("icon", sa.String(20), nullable=False, server_default="folder"),
    )


def downgrade() -> None:
    op.drop_column("projects", "icon")
