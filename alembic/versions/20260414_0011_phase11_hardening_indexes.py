"""phase11 hardening indexes

Revision ID: 20260414_0011
Revises: 20260414_0010
Create Date: 2026-04-14 01:32:00.000000
"""

from alembic import op

revision = "20260414_0011"
down_revision = "20260414_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_invoices_status", "invoices", ["status"], unique=False)
    op.create_index("ix_lab_orders_status", "lab_orders", ["status"], unique=False)
    op.create_index("ix_admissions_status", "admissions", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_admissions_status", table_name="admissions")
    op.drop_index("ix_lab_orders_status", table_name="lab_orders")
    op.drop_index("ix_invoices_status", table_name="invoices")
