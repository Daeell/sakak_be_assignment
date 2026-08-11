from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

FoodCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50, pattern=r"^[\w.-]+$"),
    AfterValidator(str.upper),
]
GroupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
ResearchYear = Annotated[int, Field(ge=1900, le=2100)]
ServingSize = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Nutrient = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class FoodBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_cd: FoodCode
    group_name: GroupName
    food_name: Name
    research_year: ResearchYear
    maker_name: Name
    ref_name: Name
    serving_size: ServingSize
    calorie: Nutrient | None = None
    carbohydrate: Nutrient | None = None
    protein: Nutrient | None = None
    fat: Nutrient | None = None
    sugars: Nutrient | None = None
    sodium: Nutrient | None = None
    cholesterol: Nutrient | None = None
    saturated_fatty_acids: Nutrient | None = None
    trans_fat: Nutrient | None = None


class FoodCreate(FoodBase):
    pass


class FoodUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_cd: FoodCode | None = None
    group_name: GroupName | None = None
    food_name: Name | None = None
    research_year: ResearchYear | None = None
    maker_name: Name | None = None
    ref_name: Name | None = None
    serving_size: ServingSize | None = None
    calorie: Nutrient | None = None
    carbohydrate: Nutrient | None = None
    protein: Nutrient | None = None
    fat: Nutrient | None = None
    sugars: Nutrient | None = None
    sodium: Nutrient | None = None
    cholesterol: Nutrient | None = None
    saturated_fatty_acids: Nutrient | None = None
    trans_fat: Nutrient | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_null_required_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        required = {
            "food_cd",
            "group_name",
            "food_name",
            "research_year",
            "maker_name",
            "ref_name",
            "serving_size",
        }
        null_fields = sorted(field for field in required if field in data and data[field] is None)
        if null_fields:
            raise ValueError(f"fields cannot be null: {', '.join(null_fields)}")
        return data

    @model_validator(mode="after")
    def require_a_change(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class FoodRead(FoodBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
