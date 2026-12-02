"""create mvp schema

Revision ID: 7a233bde3798
Revises:
Create Date: 2026-12-02

"""
from typing import Sequence, Union

from alembic import op

import app.models  # noqa: F401
from app.core.database import Base


revision: str = "7a233bde3798"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PURSE_TRIGGER_SQL = """
CREATE OR REPLACE FUNCTION public.apply_purse_transaction()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE public.season_team_participations
       SET remaining_purse = remaining_purse + NEW.amount_delta,
           updated_at = now()
     WHERE id = NEW.season_team_id
       AND season_id = NEW.season_id
       AND remaining_purse + NEW.amount_delta >= 0;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Purse balance update failed or would be negative';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_apply_purse_transaction
AFTER INSERT ON public.purse_transactions
FOR EACH ROW
EXECUTE FUNCTION public.apply_purse_transaction();

CREATE OR REPLACE FUNCTION public.prevent_purse_transaction_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Purse transactions are append-only';
END;
$$;

CREATE TRIGGER trg_prevent_purse_transaction_update
BEFORE UPDATE ON public.purse_transactions
FOR EACH ROW
EXECUTE FUNCTION public.prevent_purse_transaction_mutation();

CREATE TRIGGER trg_prevent_purse_transaction_delete
BEFORE DELETE ON public.purse_transactions
FOR EACH ROW
EXECUTE FUNCTION public.prevent_purse_transaction_mutation();
"""


PURSE_TRIGGER_DOWGRADE_SQL = """
DROP TRIGGER IF EXISTS trg_apply_purse_transaction ON public.purse_transactions;
DROP TRIGGER IF EXISTS trg_prevent_purse_transaction_update ON public.purse_transactions;
DROP TRIGGER IF EXISTS trg_prevent_purse_transaction_delete ON public.purse_transactions;
DROP FUNCTION IF EXISTS public.apply_purse_transaction();
DROP FUNCTION IF EXISTS public.prevent_purse_transaction_mutation();
"""


def upgrade() -> None:
    bind = op.get_bind()
    public_tables = [
        table
        for name, table in Base.metadata.tables.items()
        if name.startswith("public.") or "." not in name
    ]
    Base.metadata.create_all(bind=bind, tables=public_tables)
    op.execute(PURSE_TRIGGER_SQL)


def downgrade() -> None:
    bind = op.get_bind()
    op.execute(PURSE_TRIGGER_DOWGRADE_SQL)
    public_tables = [
        table
        for name, table in Base.metadata.tables.items()
        if name.startswith("public.") or "." not in name
    ]
    Base.metadata.drop_all(bind=bind, tables=public_tables)
