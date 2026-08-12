from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, Identity, Index, Numeric, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Food(Base):
    __tablename__ = "foods"
    __table_args__ = (
        CheckConstraint(
            "food_cd !~ '^[[:space:]]*$' AND group_name !~ '^[[:space:]]*$' "
            "AND food_name !~ '^[[:space:]]*$' AND maker_name !~ '^[[:space:]]*$' "
            "AND ref_name !~ '^[[:space:]]*$'",
            name="ck_foods_required_text_not_blank",
        ),
        CheckConstraint(
            "food_cd ~ '^[A-Z0-9_.-]+$'",
            name="ck_foods_food_cd_canonical",
        ),
        CheckConstraint(
            "research_year BETWEEN 1900 AND 2100",
            name="ck_foods_research_year",
        ),
        CheckConstraint("serving_size > 0", name="ck_foods_serving_size_positive"),
        CheckConstraint(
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
        Index("ix_foods_research_year", "research_year"),
        Index(
            "ix_foods_food_name_trgm",
            "food_name",
            postgresql_using="gin",
            postgresql_ops={"food_name": "gin_trgm_ops"},
        ),
        Index(
            "ix_foods_maker_name_trgm",
            "maker_name",
            postgresql_using="gin",
            postgresql_ops={"maker_name": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    food_cd: Mapped[str] = mapped_column(String(50), unique=True)
    group_name: Mapped[str] = mapped_column(String(100))
    food_name: Mapped[str] = mapped_column(String(255))
    research_year: Mapped[int] = mapped_column(SmallInteger)
    maker_name: Mapped[str] = mapped_column(String(255))
    ref_name: Mapped[str] = mapped_column(String(255))
    serving_size: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    calorie: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    carbohydrate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    protein: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    fat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    sugars: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    sodium: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    cholesterol: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    saturated_fatty_acids: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    trans_fat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
