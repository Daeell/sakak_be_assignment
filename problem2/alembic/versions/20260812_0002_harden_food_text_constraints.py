"""Harden canonical food code and whitespace constraints."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260812_0002"
down_revision: str | Sequence[str] | None = "20260812_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_foods_required_text_not_blank", "foods", type_="check")
    op.create_check_constraint(
        "ck_foods_required_text_not_blank",
        "foods",
        "food_cd !~ '^[[:space:]]*$' AND group_name !~ '^[[:space:]]*$' "
        "AND food_name !~ '^[[:space:]]*$' AND maker_name !~ '^[[:space:]]*$' "
        "AND ref_name !~ '^[[:space:]]*$'",
    )
    op.create_check_constraint(
        "ck_foods_food_cd_canonical",
        "foods",
        "food_cd ~ '^[A-Z0-9_.-]+$'",
    )


def downgrade() -> None:
    op.drop_constraint("ck_foods_food_cd_canonical", "foods", type_="check")
    op.drop_constraint("ck_foods_required_text_not_blank", "foods", type_="check")
    op.create_check_constraint(
        "ck_foods_required_text_not_blank",
        "foods",
        sa.text(
            "btrim(food_cd) <> '' AND btrim(group_name) <> '' "
            "AND btrim(food_name) <> '' AND btrim(maker_name) <> '' "
            "AND btrim(ref_name) <> ''"
        ),
    )
