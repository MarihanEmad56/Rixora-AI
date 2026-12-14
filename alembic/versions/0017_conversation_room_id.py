from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0017_conversation_room_id"
down_revision = "0016_stripe_subscription_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not inspector.has_table("conversation"):
        raise RuntimeError("Table 'conversation' does not exist.")

    if not inspector.has_table("room"):
        raise RuntimeError("Table 'room' does not exist.")

    columns = {
        column["name"]
        for column in inspector.get_columns("conversation")
    }

    if "room_id" not in columns:
        op.add_column(
            "conversation",
            sa.Column("room_id", sa.Integer(), nullable=True),
        )

    inspector = inspect(bind)

    foreign_keys = inspector.get_foreign_keys("conversation")
    has_room_fk = any(
        fk.get("constrained_columns") == ["room_id"]
        and fk.get("referred_table") == "room"
        and fk.get("referred_columns") == ["id"]
        for fk in foreign_keys
    )

    if not has_room_fk:
        op.create_foreign_key(
            "fk_conversation_room_id_room",
            "conversation",
            "room",
            ["room_id"],
            ["id"],
        )

    indexes = {
        index["name"]
        for index in inspector.get_indexes("conversation")
    }

    if "ix_conversation_room_id" not in indexes:
        op.create_index(
            "ix_conversation_room_id",
            "conversation",
            ["room_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not inspector.has_table("conversation"):
        return

    indexes = {
        index["name"]
        for index in inspector.get_indexes("conversation")
    }

    if "ix_conversation_room_id" in indexes:
        op.drop_index(
            "ix_conversation_room_id",
            table_name="conversation",
        )

    foreign_keys = inspector.get_foreign_keys("conversation")
    for fk in foreign_keys:
        if (
            fk.get("constrained_columns") == ["room_id"]
            and fk.get("referred_table") == "room"
        ):
            if fk.get("name"):
                op.drop_constraint(
                    fk["name"],
                    "conversation",
                    type_="foreignkey",
                )

    columns = {
        column["name"]
        for column in inspect(bind).get_columns("conversation")
    }

    if "room_id" in columns:
        op.drop_column("conversation", "room_id")
