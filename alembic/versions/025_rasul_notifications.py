"""Track delivery of Rasul posting instructions."""
from alembic import op
import sqlalchemy as sa

revision = "025"
down_revision = "024"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("rasul_postings", sa.Column("notified_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("rasul_postings", "notified_at")
