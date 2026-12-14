"""Add missing stripe_subscription_id column to hotel."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# Revision identifiers
revision = "0016_stripe_subscription_id"
down_revision = "0015_subscription"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    existing_columns = {
        column["name"] for column in inspector.get_columns("hotel")
    }

    if "stripe_subscription_id" not in existing_columns:
        op.add_column(
            "hotel",
            sa.Column("stripe_subscription_id", sa.String(), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    existing_columns = {
        column["name"] for column in inspector.get_columns("hotel")
    }

    if "stripe_subscription_id" in existing_columns:
        op.drop_column("hotel", "stripe_subscription_id")
