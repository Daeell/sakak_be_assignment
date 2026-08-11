from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook

SOURCE_HEADERS = [
    "식품코드",
    "식품대분류",
    "식품명",
    "연도",
    "지역 / 제조사",
    "성분표출처",
    "1회제공량",
    "에너지(㎉)",
    "탄수화물(g)",
    "단백질(g)",
    "지방(g)",
    "총당류(g)",
    "나트륨(㎎)",
    "콜레스테롤(㎎)",
    "총 포화 지방산(g)",
    "트랜스 지방산(g)",
]


def source_row(food_cd: str = "D000001", **changes: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "식품코드": food_cd,
        "식품대분류": "구이류",
        "식품명": " 닭갈비 ",
        "연도": "2019",
        "지역 / 제조사": " 전국(대표) ",
        "성분표출처": "외식영양성분자료집",
        "1회제공량": "400",
        "에너지(㎉)": "595.61",
        "탄수화물(g)": "44.9",
        "단백질(g)": "45.9",
        "지방(g)": "25.8",
        "총당류(g)": "21.2",
        "나트륨(㎎)": "1535.83",
        "콜레스테롤(㎎)": "193.4",
        "총 포화 지방산(g)": "6",
        "트랜스 지방산(g)": "0.2",
    }
    row.update(changes)
    return row


def write_source_workbook(
    path: Path,
    rows: list[dict[str, Any]],
    headers: list[str] | None = None,
) -> Path:
    workbook = Workbook()
    worksheet = workbook.active
    selected_headers = headers or SOURCE_HEADERS
    worksheet.append(selected_headers)
    for row in rows:
        worksheet.append([row.get(header) for header in selected_headers])
    workbook.save(path)
    return path


def set_incorrect_dimension(path: Path) -> Path:
    rewritten = path.with_name(f"rewritten-{path.name}")
    with ZipFile(path) as source, ZipFile(rewritten, "w", ZIP_DEFLATED) as target:
        for entry in source.infolist():
            data = source.read(entry.filename)
            if entry.filename == "xl/worksheets/sheet1.xml":
                start = data.index(b"<dimension ")
                end = data.index(b"/>", start) + 2
                data = data[:start] + b'<dimension ref="A1:A1"/>' + data[end:]
            target.writestr(entry, data)
    rewritten.replace(path)
    return path
