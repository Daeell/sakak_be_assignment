import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.importer import HeaderMismatchError, ImportRejectedError, ImportSummary, import_foods


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def print_summary(summary: ImportSummary, *, rolled_back: bool) -> None:
    output = asdict(summary)
    output["success"] = 0 if rolled_back else summary.inserted
    output["rolled_back"] = rolled_back
    print(json.dumps(output, ensure_ascii=False, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    import_parser = commands.add_parser("import-foods", help="Import or update foods from XLSX")
    import_parser.add_argument("--file", required=True, type=Path)
    import_parser.add_argument("--batch-size", type=positive_int, default=500)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with SessionLocal.begin() as session:
            summary = import_foods(session, args.file, args.batch_size)
    except ImportRejectedError as exc:
        print_summary(exc.summary, rolled_back=True)
        return 2
    except HeaderMismatchError as exc:
        print(f"import failed: {exc}", file=sys.stderr)
        return 1
    except (OSError, BadZipFile, InvalidFileException):
        print(f"import failed: cannot read {args.file}", file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print("import failed: database operation failed", file=sys.stderr)
        return 1
    print_summary(summary, rolled_back=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
