"""Add settlement instructions for Buruuj Rasul facilities."""
from alembic import op
import sqlalchemy as sa

revision = "024"
down_revision = "023"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("buruuj_rasul_facilities", sa.Column("maturity_date", sa.Date()))
    op.add_column("buruuj_rasul_facilities", sa.Column("sedania_fee_bps", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("buruuj_rasul_facilities", sa.Column("buruuj_fee_bps", sa.Integer(), nullable=False, server_default="0"))
    op.create_table(
        "rasul_postings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("facility_id", sa.String(36), sa.ForeignKey("buruuj_rasul_facilities.id"), nullable=False),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("external_reference", sa.String(256)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("facility_id", "kind"),
    )
    op.create_index("ix_rasul_postings_facility_id", "rasul_postings", ["facility_id"])
    op.create_index("ix_rasul_postings_institution_id", "rasul_postings", ["institution_id"])


def downgrade():
    op.drop_table("rasul_postings")
    op.drop_column("buruuj_rasul_facilities", "maturity_date")
    op.drop_column("buruuj_rasul_facilities", "sedania_fee_bps")
    op.drop_column("buruuj_rasul_facilities", "buruuj_fee_bps")
