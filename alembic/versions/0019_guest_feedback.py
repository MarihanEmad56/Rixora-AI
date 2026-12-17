"""Create hotel-scoped guest feedback records."""

from alembic import op
import sqlalchemy as sa


revision = "0019_guest_feedback"
down_revision = "0018_guest_portal_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guest_feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hotel_id", sa.Integer(), sa.ForeignKey("hotel.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("conversation.id", ondelete="SET NULL"), nullable=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("task.id", ondelete="SET NULL"), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("original_text", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=50), nullable=True),
        sa.Column("source", sa.String(length=30), nullable=False, server_default="GUEST_PORTAL"),
        sa.Column("language", sa.String(length=10), nullable=True),
        sa.Column("sentiment", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("rating IS NULL OR (rating >= 1 AND rating <= 5)", name="ck_guest_feedback_rating"),
    )
    op.create_index("ix_guest_feedback_hotel_id", "guest_feedback", ["hotel_id"])
    op.create_index("ix_guest_feedback_conversation_id", "guest_feedback", ["conversation_id"])
    op.create_index("ix_guest_feedback_task_id", "guest_feedback", ["task_id"])
    op.create_index("ix_guest_feedback_created_at", "guest_feedback", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_guest_feedback_created_at", table_name="guest_feedback")
    op.drop_index("ix_guest_feedback_task_id", table_name="guest_feedback")
    op.drop_index("ix_guest_feedback_conversation_id", table_name="guest_feedback")
    op.drop_index("ix_guest_feedback_hotel_id", table_name="guest_feedback")
    op.drop_table("guest_feedback")
