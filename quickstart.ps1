# Quickstart demo for csv-export-guard (Windows PowerShell)
Write-Host "=== 1. Clean Export (expect exit 0) ===" -ForegroundColor Green
python -m csv_export_guard examples/clean_export.csv --baseline examples/clean_baseline.csv --key-col order_id
Write-Host "Exit code: $LASTEXITCODE`n"

Write-Host "=== 2. Broken Export (expect exit 1) ===" -ForegroundColor Yellow
python -m csv_export_guard examples/broken_export.csv --baseline examples/clean_baseline.csv --key-col order_id
Write-Host "Exit code: $LASTEXITCODE"
