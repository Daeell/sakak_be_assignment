from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from warnings import catch_warnings, filterwarnings

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Food
from app.schemas import FoodCreate

SOURCE_COLUMNS = {
    "food_cd": "식품코드",
    "group_name": "식품대분류",
    "food_name": "식품명",
    "research_year": "연도",
    "maker_name": "지역 / 제조사",
    "ref_name": "성분표출처",
    "serving_size": "1회제공량",
    "calorie": "에너지(㎉)",
    "carbohydrate": "탄수화물(g)",
    "protein": "단백질(g)",
    "fat": "지방(g)",
    "sugars": "총당류(g)",
    "sodium": "나트륨(㎎)",
    "cholesterol": "콜레스테롤(㎎)",
    "saturated_fatty_acids": "총 포화 지방산(g)",
    "trans_fat": "트랜스 지방산(g)",
}
NUTRIENT_FIELDS = (
    "calorie",
    "carbohydrate",
    "protein",
    "fat",
    "sugars",
    "sodium",
    "cholesterol",
    "saturated_fatty_acids",
    "trans_fat",
)
FOOD_FIELDS = tuple(SOURCE_COLUMNS)
MAX_REPORTED_ISSUES = 20


class HeaderMismatchError(ValueError):
    pass


class RowValidationError(ValueError):
    def __init__(self, row_number: int, reason: str) -> None:
        self.row_number = row_number
        self.reason = reason
        super().__init__(f"row {row_number}: {reason}")


@dataclass(frozen=True)
class SourceRow:
    row_number: int
    values: dict[str, object]


@dataclass(frozen=True)
class ParsedFood:
    row_number: int
    food: FoodCreate
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ImportIssue:
    row_number: int
    reason: str


@dataclass
class ImportSummary:
    processed: int = 0
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    duplicates: int = 0
    failed: int = 0
    warnings: int = 0
    issues: list[ImportIssue] = field(default_factory=list)

    def report(self, row_number: int, reason: str) -> None:
        if len(self.issues) < MAX_REPORTED_ISSUES:
            self.issues.append(ImportIssue(row_number, reason))


class ImportRejectedError(ValueError):
    def __init__(self, summary: ImportSummary) -> None:
        self.summary = summary
        super().__init__(f"import rejected with {summary.failed} invalid rows")


def iter_xlsx_rows(path: str | Path) -> Iterator[SourceRow]:
    with catch_warnings():
        filterwarnings("ignore", message="Workbook contains no default style", category=UserWarning)
        workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook.active
        worksheet.reset_dimensions()
        rows = worksheet.iter_rows(values_only=True)
        raw_headers = next(rows, None)
        if raw_headers is None:
            raise HeaderMismatchError("workbook has no header row")
        headers = ["" if value is None else str(value).strip() for value in raw_headers]
        duplicates = sorted(header for header in set(headers) if headers.count(header) > 1)
        missing = sorted(set(SOURCE_COLUMNS.values()) - set(headers))
        if missing or duplicates:
            parts = []
            if missing:
                parts.append(f"missing headers: {', '.join(missing)}")
            if duplicates:
                parts.append(f"duplicate headers: {', '.join(duplicates)}")
            raise HeaderMismatchError("; ".join(parts))
        indexes = {field: headers.index(header) for field, header in SOURCE_COLUMNS.items()}
        for row_number, row in enumerate(rows, start=2):
            yield SourceRow(
                row_number=row_number,
                values={
                    field: row[index] if index < len(row) else None
                    for field, index in indexes.items()
                },
            )
    finally:
        workbook.close()


def normalize_food(source: SourceRow) -> ParsedFood:
    values = dict(source.values)
    warnings = []
    for field_name in ("serving_size", *NUTRIENT_FIELDS):
        header = SOURCE_COLUMNS[field_name]
        raw_value = values[field_name]
        text_value = "" if raw_value is None else str(raw_value).strip()
        if text_value in {"", "-", "1g 미만"}:
            values[field_name] = None
            if text_value == "1g 미만":
                warnings.append(f"{header}: '1g 미만' mapped to NULL")
            continue
        try:
            decimal_value = Decimal(text_value)
        except InvalidOperation as exc:
            raise RowValidationError(
                source.row_number, f"{header}: {raw_value!r} is not a decimal"
            ) from exc
        if not decimal_value.is_finite():
            raise RowValidationError(source.row_number, f"{header}: value must be finite")
        values[field_name] = decimal_value
    try:
        food = FoodCreate.model_validate(values)
    except ValidationError as exc:
        reasons = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise RowValidationError(source.row_number, reasons) from exc
    return ParsedFood(source.row_number, food, tuple(warnings))


def import_foods(session: Session, path: str | Path, batch_size: int = 500) -> ImportSummary:
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    summary = ImportSummary()
    seen: dict[str, tuple[object, ...]] = {}
    batch: list[dict[str, Any]] = []
    for source in iter_xlsx_rows(path):
        summary.processed += 1
        try:
            parsed = normalize_food(source)
        except RowValidationError as exc:
            summary.failed += 1
            summary.report(exc.row_number, exc.reason)
            continue
        values = parsed.food.model_dump()
        signature = tuple(values[field] for field in FOOD_FIELDS)
        previous = seen.get(parsed.food.food_cd)
        if previous is not None:
            summary.duplicates += 1
            if previous != signature:
                summary.failed += 1
                summary.report(parsed.row_number, f"conflicting duplicate {parsed.food.food_cd}")
            continue
        seen[parsed.food.food_cd] = signature
        summary.warnings += len(parsed.warnings)
        batch.append(values)
        if len(batch) >= batch_size:
            _flush_batch(session, batch, summary)
            batch.clear()
    if batch:
        _flush_batch(session, batch, summary)
    if summary.failed:
        raise ImportRejectedError(summary)
    return summary


def _flush_batch(session: Session, batch: list[dict[str, Any]], summary: ImportSummary) -> None:
    codes = [values["food_cd"] for values in batch]
    existing = {
        food.food_cd: food
        for food in session.scalars(select(Food).where(Food.food_cd.in_(codes))).all()
    }
    for values in batch:
        food = existing.get(values["food_cd"])
        if food is None:
            session.add(Food(**values))
            summary.inserted += 1
        elif all(getattr(food, field) == values[field] for field in FOOD_FIELDS):
            summary.skipped += 1
        else:
            for field in FOOD_FIELDS:
                setattr(food, field, values[field])
            summary.updated += 1
    session.flush()
