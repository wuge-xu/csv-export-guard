"""Unit tests for csv-export-guard (BOM, missing cols, duplicate/blank keys, malformed rows, row drop, exit codes, PII safety)."""

from __future__ import annotations

import json
from pathlib import Path

from csv_export_guard.checker import UTF8_BOM, check_csv_export
from csv_export_guard.cli import main


def test_clean_export_passes_with_exit_0(tmp_path: Path) -> None:
    base = tmp_path / "base.csv"
    target = tmp_path / "target.csv"
    base.write_text("id,email,total\n1,a@example.com,10\n2,b@example.com,20\n", encoding="utf-8")
    target.write_text("id,email,total\n1,a@example.com,10\n2,b@example.com,20\n", encoding="utf-8")

    rc = main([str(target), "--baseline", str(base), "--key-col", "id"])
    assert rc == 0


def test_broken_export_catches_all_defects_without_leaking_values(tmp_path: Path, capsys) -> None:
    base = tmp_path / "base.csv"
    target = tmp_path / "broken.csv"
    base.write_text("id,email,total,currency\n1,a@example.com,10,USD\n2,b@example.com,20,USD\n3,c@example.com,30,USD\n4,d@example.com,40,USD\n", encoding="utf-8")
    # UTF-8 BOM + missing 'currency' + duplicate key SECRET_KEY_999 + blank key + malformed row + 25% drop
    content = (
        "id,email,total\n"
        "SECRET_KEY_999,secret@corp.test,10\n"
        "SECRET_KEY_999,secret2@corp.test,20\n"
        ",blank@corp.test,30,EXTRA_COL\n"
    ).encode("utf-8")
    target.write_bytes(UTF8_BOM + content)

    out_json = tmp_path / "report.json"
    rc = main([str(target), "--baseline", str(base), "--key-col", "id", "--json-out", str(out_json)])
    captured = capsys.readouterr().out

    assert rc == 1
    assert "SECRET_KEY_999" not in captured
    assert "secret@corp.test" not in captured

    data = json.loads(out_json.read_text(encoding="utf-8"))
    codes = {i["code"] for i in data["issues"]}
    assert {"UTF8_BOM_DETECTED", "MISSING_COLUMNS", "DUPLICATE_KEY", "BLANK_KEY", "MALFORMED_ROW_WIDTH", "ROW_COUNT_DROP"} <= codes


def test_invalid_input_returns_exit_2(tmp_path: Path) -> None:
    rc = main([str(tmp_path / "does_not_exist.csv")])
    assert rc == 2


def test_allow_bom_flag_permits_bom(tmp_path: Path) -> None:
    target = tmp_path / "bom_ok.csv"
    target.write_bytes(UTF8_BOM + b"id,name\n1,alpha\n2,beta\n")
    report = check_csv_export(target, key_column="id", forbid_bom=False)
    assert report.passed is True
    assert report.exit_code == 0
