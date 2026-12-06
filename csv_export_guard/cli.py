"""Command-line interface for csv-export-guard (exit 0=pass, 1=defect, 2=bad config/input)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from .checker import check_csv_export


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="csv-export-guard",
        description="Zero-dependency CSV export QA & regression gate (exit 0=pass, 1=defect, 2=invalid input).",
    )
    p.add_argument("target", type=Path, help="Path to the CSV export file to validate")
    p.add_argument("--baseline", type=Path, default=None, help="Optional known-good baseline CSV for schema & row-drop checks")
    p.add_argument("--required-cols", type=str, default="", help="Comma-separated required column names")
    p.add_argument("--key-col", type=str, default=None, help="Primary key column name to enforce non-blank & unique")
    p.add_argument("--allow-bom", action="store_true", help="Allow UTF-8 BOM instead of failing on it")
    p.add_argument("--max-row-drop-pct", type=float, default=20.0, help="Max allowed row-count drop %% vs baseline (default: 20)")
    p.add_argument("--json-out", type=Path, default=None, help="Optional path to write machine-readable JSON report")
    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    req_cols = [c.strip() for c in args.required_cols.split(",") if c.strip()]

    try:
        report = check_csv_export(
            args.target,
            baseline_path=args.baseline,
            required_columns=req_cols,
            key_column=args.key_col,
            forbid_bom=not args.allow_bom,
            max_row_drop_pct=args.max_row_drop_pct,
        )
    except (FileNotFoundError, ValueError, UnicodeDecodeError) as exc:
        print(f"[ERROR] Invalid input/config: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    status = "PASS" if report.passed else "FAIL"
    print(f"[{status}] {report.target} | rows={report.row_count} | cols={len(report.columns)} | bom={report.has_utf8_bom}")
    for issue in report.issues:
        rows_str = f" (rows: {issue.row_numbers})" if issue.row_numbers else ""
        print(f"  - [{issue.severity}] {issue.code}: {issue.message}{rows_str}")
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
