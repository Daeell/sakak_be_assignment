import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.importer import HeaderMismatchError, import_foods


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    import_parser = commands.add_parser("import-foods", help="Import or update foods from XLSX")
    import_parser.add_argument("--file", required=True, type=Path)
    import_parser.add_argument("--batch-size", type=int, default=500)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "import-foods":
        return 1
    try:
        with SessionLocal.begin() as session:
            summary = import_foods(session, args.file, args.batch_size)
    except HeaderMismatchError as exc:
        print(f"import failed: {exc}", file=sys.stderr)
        return 1
    except (OSError, InvalidFileException):
        print(f"import failed: cannot read {args.file}", file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print("import failed: database operation failed", file=sys.stderr)
        return 1
    output = asdict(summary)
    output["success"] = summary.inserted
    print(json.dumps(output, ensure_ascii=False, default=str))
    return 2 if summary.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
