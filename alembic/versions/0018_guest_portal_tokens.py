"""Add independent QR bearer tokens for the web guest portal."""

from alembic import op
import sqlalchemy as sa


revision = "0018_guest_portal_tokens"
down_revision = "0017_conversation_room_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guest_portal_token",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("public_id", sa.String(length=32), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["room_id"], ["room.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("public_id", name="uq_guest_portal_token_public_id"),
        sa.UniqueConstraint("token_hash", name="uq_guest_portal_token_hash"),
    )
    op.create_index("ix_guest_portal_token_hotel_id", "guest_portal_token", ["hotel_id"])
    op.create_index("ix_guest_portal_token_room_id", "guest_portal_token", ["room_id"])


def downgrade() -> None:
    op.drop_index("ix_guest_portal_token_room_id", table_name="guest_portal_token")
    op.drop_index("ix_guest_portal_token_hotel_id", table_name="guest_portal_token")
    op.drop_table("guest_portal_token")
