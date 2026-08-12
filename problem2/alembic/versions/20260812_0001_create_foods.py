"""Create the foods table and search indexes."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260812_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table(
        "foods",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("food_cd", sa.String(length=50), nullable=False),
        sa.Column("group_name", sa.String(length=100), nullable=False),
        sa.Column("food_name", sa.String(length=255), nullable=False),
        sa.Column("research_year", sa.SmallInteger(), nullable=False),
        sa.Column("maker_name", sa.String(length=255), nullable=False),
        sa.Column("ref_name", sa.String(length=255), nullable=False),
        sa.Column("serving_size", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("calorie", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("carbohydrate", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("protein", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("fat", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("sugars", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("sodium", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("cholesterol", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("saturated_fatty_acids", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("trans_fat", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.CheckConstraint(
            "btrim(food_cd) <> '' AND btrim(group_name) <> '' "
            "AND btrim(food_name) <> '' AND btrim(maker_name) <> '' "
            "AND btrim(ref_name) <> ''",
            name="ck_foods_required_text_not_blank",
        ),
        sa.CheckConstraint(
            "research_year BETWEEN 1900 AND 2100",
            name="ck_foods_research_year",
        ),
        sa.CheckConstraint("serving_size > 0", name="ck_foods_serving_size_positive"),
        sa.CheckConstraint(
            "(calorie IS NULL OR calorie >= 0) "
            "AND (carbohydrate IS NULL OR carbohydrate >= 0) "
            "AND (protein IS NULL OR protein >= 0) "
            "AND (fat IS NULL OR fat >= 0) "
            "AND (sugars IS NULL OR sugars >= 0) "
            "AND (sodium IS NULL OR sodium >= 0) "
            "AND (cholesterol IS NULL OR cholesterol >= 0) "
            "AND (saturated_fatty_acids IS NULL OR saturated_fatty_acids >= 0) "
            "AND (trans_fat IS NULL OR trans_fat >= 0)",
            name="ck_foods_nutrients_nonnegative",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_foods")),
        sa.UniqueConstraint("food_cd", name="uq_foods_food_cd"),
    )
    op.create_index("ix_foods_research_year", "foods", ["research_year"])
    op.create_index(
        "ix_foods_food_name_trgm",
        "foods",
        ["food_name"],
        postgresql_using="gin",
        postgresql_ops={"food_name": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_foods_maker_name_trgm",
        "foods",
        ["maker_name"],
        postgresql_using="gin",
        postgresql_ops={"maker_name": "gin_trgm_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_foods_maker_name_trgm", table_name="foods")
    op.drop_index("ix_foods_food_name_trgm", table_name="foods")
    op.drop_index("ix_foods_research_year", table_name="foods")
    op.drop_table("foods")
