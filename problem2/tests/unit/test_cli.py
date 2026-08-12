import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zipfile import BadZipFile

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import cli
from app.importer import HeaderMismatchError, ImportRejectedError, ImportSummary


def _session_local() -> SimpleNamespace:
    @contextmanager
    def begin() -> Iterator[object]:
        yield object()

    return SimpleNamespace(begin=begin)


def test_cli_prints_machine_readable_success_summary(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary = ImportSummary(processed=2, inserted=2, warnings=1)

    def fake_import(session: object, path: Path, batch_size: int) -> ImportSummary:
        assert path == Path("foods.xlsx")
        assert batch_size == 7
        return summary

    monkeypatch.setattr(cli, "SessionLocal", _session_local())
    monkeypatch.setattr(cli, "import_foods", fake_import)

    assert cli.main(["import-foods", "--file", "foods.xlsx", "--batch-size", "7"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["inserted"] == output["success"] == 2
    assert output["processed"] == 2
    assert output["warnings"] == 1
    assert output["rolled_back"] is False


def test_cli_reports_rejected_import_and_rolls_back(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary = ImportSummary(processed=3, inserted=1, duplicates=1, failed=1)

    def reject_import(*args: Any, **kwargs: Any) -> ImportSummary:
        raise ImportRejectedError(summary)

    monkeypatch.setattr(cli, "SessionLocal", _session_local())
    monkeypatch.setattr(cli, "import_foods", reject_import)

    assert cli.main(["import-foods", "--file", "conflict.xlsx"]) == 2
    output = json.loads(capsys.readouterr().out)
    assert output["failed"] == 1
    assert output["duplicates"] == 1
    assert output["success"] == 0
    assert output["rolled_back"] is True


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (HeaderMismatchError("missing headers: 식품코드"), "missing headers"),
        (OSError(), "cannot read foods.xlsx"),
        (BadZipFile(), "cannot read foods.xlsx"),
        (SQLAlchemyError(), "database operation failed"),
    ],
)
def test_cli_sanitizes_import_failures(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
    expected: str,
) -> None:
    def fail_import(*args: Any, **kwargs: Any) -> ImportSummary:
        raise error

    monkeypatch.setattr(cli, "SessionLocal", _session_local())
    monkeypatch.setattr(cli, "import_foods", fail_import)

    assert cli.main(["import-foods", "--file", "foods.xlsx"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert expected in captured.err


def test_cli_rejects_nonpositive_batch_size_without_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exited:
        cli.main(["import-foods", "--file", "foods.xlsx", "--batch-size", "0"])

    assert exited.value.code == 2
    assert "must be at least 1" in capsys.readouterr().err
