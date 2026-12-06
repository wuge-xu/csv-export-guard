"""Core deterministic CSV export QA checker (privacy-safe: reports locations/counts, never cell values)."""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

UTF8_BOM = b"\xef\xbb\xbf"


@dataclass
class CheckIssue:
    code: str
    severity: str  # "ERROR" | "WARN"
    message: str
    row_numbers: list[int] = field(default_factory=list)


@dataclass
class CheckReport:
    target: str
    baseline: Optional[str]
    passed: bool
    exit_code: int
    row_count: int
    baseline_row_count: Optional[int]
    has_utf8_bom: bool
    columns: list[str]
    issues: list[CheckIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "baseline": self.baseline,
            "passed": self.passed,
            "exit_code": self.exit_code,
            "row_count": self.row_count,
            "baseline_row_count": self.baseline_row_count,
            "has_utf8_bom": self.has_utf8_bom,
            "columns": self.columns,
            "issue_count": len(self.issues),
            "issues": [asdict(i) for i in self.issues],
        }


def _read_csv_file(path: Path) -> tuple[bool, list[str], list[list[str]]]:
    raw = path.read_bytes()
    has_bom = raw.startswith(UTF8_BOM)
    text = raw[3:].decode("utf-8") if has_bom else raw.decode("utf-8")
    reader = csv.reader(io.StringIO(text, newline=""))
    rows = list(reader)
    if not rows:
        return has_bom, [], []
    return has_bom, rows[0], rows[1:]


def check_csv_export(
    target_path: Path,
    *,
    baseline_path: Optional[Path] = None,
    required_columns: Optional[list[str]] = None,
    key_column: Optional[str] = None,
    forbid_bom: bool = True,
    max_row_drop_pct: float = 20.0,
    max_sample_rows: int = 10,
) -> CheckReport:
    """Validate a target CSV export against schema, BOM, key uniqueness, and optional baseline."""
    if not target_path.exists() or not target_path.is_file():
        raise FileNotFoundError(f"Target CSV not found: {target_path}")
    if baseline_path is not None and (not baseline_path.exists() or not baseline_path.is_file()):
        raise FileNotFoundError(f"Baseline CSV not found: {baseline_path}")
    if max_row_drop_pct < 0 or max_row_drop_pct > 100:
        raise ValueError("max_row_drop_pct must be between 0 and 100")

    has_bom, header, data_rows = _read_csv_file(target_path)
    issues: list[CheckIssue] = []

    if not header:
        issues.append(CheckIssue("EMPTY_FILE", "ERROR", "Target CSV has no header row."))
        return CheckReport(
            target=str(target_path),
            baseline=str(baseline_path) if baseline_path else None,
            passed=False,
            exit_code=1,
            row_count=0,
            baseline_row_count=None,
            has_utf8_bom=has_bom,
            columns=[],
            issues=issues,
        )

    if forbid_bom and has_bom:
        issues.append(
            CheckIssue(
                "UTF8_BOM_DETECTED",
                "ERROR",
                "File starts with UTF-8 BOM (0xEF 0xBB 0xBF), which silently corrupts first column name in strict importers.",
                row_numbers=[1],
            )
        )

    # Duplicate header names
    seen_headers: set[str] = set()
    dup_headers: list[str] = []
    for col in header:
        if col in seen_headers and col not in dup_headers:
            dup_headers.append(col)
        seen_headers.add(col)
    if dup_headers:
        issues.append(
            CheckIssue("DUPLICATE_HEADER", "ERROR", f"Duplicate column headers detected: {', '.join(dup_headers)}", [1])
        )

    # Required columns
    req_cols = list(required_columns or [])
    baseline_row_count: Optional[int] = None
    if baseline_path is not None:
        _, base_header, base_rows = _read_csv_file(baseline_path)
        baseline_row_count = len(base_rows)
        for col in base_header:
            if col not in req_cols:
                req_cols.append(col)

    missing_cols = [c for c in req_cols if c not in header]
    if missing_cols:
        issues.append(
            CheckIssue(
                "MISSING_COLUMNS",
                "ERROR",
                f"Missing {len(missing_cols)} required column(s): {', '.join(missing_cols)}",
                row_numbers=[1],
            )
        )

    # Malformed row widths
    expected_width = len(header)
    malformed_rows: list[int] = []
    for idx, row in enumerate(data_rows, start=2):
        if len(row) != expected_width:
            malformed_rows.append(idx)
    if malformed_rows:
        issues.append(
            CheckIssue(
                "MALFORMED_ROW_WIDTH",
                "ERROR",
                f"{len(malformed_rows)} row(s) do not match header width ({expected_width} columns).",
                row_numbers=malformed_rows[:max_sample_rows],
            )
        )

    # Key column checks (blank & duplicate keys — NEVER log raw key values to protect PII in CI logs)
    if key_column:
        if key_column not in header:
            issues.append(
                CheckIssue(
                    "MISSING_KEY_COLUMN",
                    "ERROR",
                    f"Configured key column '{key_column}' is missing from header.",
                    row_numbers=[1],
                )
            )
        else:
            key_idx = header.index(key_column)
            seen_keys: dict[str, int] = {}
            blank_key_rows: list[int] = []
            dup_key_rows: list[int] = []
            for idx, row in enumerate(data_rows, start=2):
                val = row[key_idx].strip() if key_idx < len(row) else ""
                if not val:
                    blank_key_rows.append(idx)
                elif val in seen_keys:
                    dup_key_rows.append(idx)
                else:
                    seen_keys[val] = idx
            if blank_key_rows:
                issues.append(
                    CheckIssue(
                        "BLANK_KEY",
                        "ERROR",
                        f"{len(blank_key_rows)} row(s) have a blank value in key column '{key_column}'.",
                        row_numbers=blank_key_rows[:max_sample_rows],
                    )
                )
            if dup_key_rows:
                issues.append(
                    CheckIssue(
                        "DUPLICATE_KEY",
                        "ERROR",
                        f"{len(dup_key_rows)} row(s) have duplicate values in key column '{key_column}'.",
                        row_numbers=dup_key_rows[:max_sample_rows],
                    )
                )

    # Row-count drop check against baseline
    if baseline_row_count is not None and baseline_row_count > 0:
        drop_pct = ((baseline_row_count - len(data_rows)) / baseline_row_count) * 100.0
        if drop_pct > max_row_drop_pct:
            issues.append(
                CheckIssue(
                    "ROW_COUNT_DROP",
                    "ERROR",
                    (
                        f"Row count dropped by {drop_pct:.1f}% "
                        f"({baseline_row_count} -> {len(data_rows)}, max allowed {max_row_drop_pct:.1f}%)."
                    ),
                )
            )

    passed = not any(i.severity == "ERROR" for i in issues)
    return CheckReport(
        target=str(target_path),
        baseline=str(baseline_path) if baseline_path else None,
        passed=passed,
        exit_code=0 if passed else 1,
        row_count=len(data_rows),
        baseline_row_count=baseline_row_count,
        has_utf8_bom=has_bom,
        columns=header,
        issues=issues,
    )
