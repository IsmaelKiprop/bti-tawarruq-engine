"""Add Buruuj Rasul financing and deposit records."""
from alembic import op
import sqlalchemy as sa

revision = "023"
down_revision = "022"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "buruuj_rasul_facilities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id"), nullable=False),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("request_id", sa.String(128), nullable=False),
        sa.Column("product", sa.String(16), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("profit_rate", sa.Numeric(12, 8), nullable=False),
        sa.Column("profit_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("tenor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("casa_account", sa.String(64), nullable=False),
        sa.Column("commodity", sa.String(128), nullable=False),
        sa.Column("supplier", sa.String(128), nullable=False),
        sa.Column("purchaser", sa.String(128), nullable=False),
        sa.Column("product_code", sa.String(30), nullable=False),
        sa.Column("delivery_mode", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("as_sidq_ref", sa.String(100), unique=True),
        sa.Column("as_sidq_result", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("institution_id", "request_id"),
    )
    op.create_index("ix_buruuj_rasul_facilities_institution_id", "buruuj_rasul_facilities", ["institution_id"])


def downgrade():
    op.drop_table("buruuj_rasul_facilities")
