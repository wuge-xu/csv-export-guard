# csv-export-guard

**Catch dropped columns, silent UTF-8 BOM corruption, duplicate IDs, malformed rows, and sudden row-count drops before a broken CSV hits production.**

- **Try it in your browser (zero install, 100% client-side)**: https://wuge-xu.github.io/csv-guard.html
- **Zero dependencies**: Pure Python 3.10+ standard library (privacy-safe CI logs — reports row numbers & counts, never dumps sensitive cell values).

---

## What It Catches (Real Output)

```text
$ python -m csv_export_guard examples/broken_export.csv --baseline examples/clean_baseline.csv --key-col order_id
[FAIL] examples/broken_export.csv | rows=3 | cols=4 | bom=True
  - [ERROR] UTF8_BOM_DETECTED: File starts with UTF-8 BOM (0xEF 0xBB 0xBF), which silently corrupts first column name in strict importers. (rows: [1])
  - [ERROR] MISSING_COLUMNS: Missing 1 required column(s): currency (rows: [1])
  - [ERROR] MALFORMED_ROW_WIDTH: 1 row(s) do not match header width (4 columns). (rows: [4])
  - [ERROR] BLANK_KEY: 1 row(s) have a blank value in key column 'order_id'. (rows: [4])
  - [ERROR] DUPLICATE_KEY: 1 row(s) have duplicate values in key column 'order_id'. (rows: [3])
  - [ERROR] ROW_COUNT_DROP: Row count dropped by 40.0% (5 -> 3, max allowed 20.0%).
# Exit code: 1
```

Clean export against the same baseline:

```text
$ python -m csv_export_guard examples/clean_export.csv --baseline examples/clean_baseline.csv --key-col order_id
[PASS] examples/clean_export.csv | rows=5 | cols=5 | bom=False
# Exit code: 0
```

---

## Deterministic Exit Codes

| Exit Code | Meaning |
|---|---|
| `0` | All checks passed |
| `1` | Data defect or schema/row-count regression detected |
| `2` | Invalid input path, encoding error, or bad CLI configuration |

---

## Quickstart

```bash
git clone https://github.com/wuge-xu/csv-export-guard.git
cd csv-export-guard
python -m csv_export_guard examples/clean_export.csv --baseline examples/clean_baseline.csv --key-col order_id
```

On Windows PowerShell:

```powershell
.\quickstart.ps1
```

Drop into GitHub Actions (see [`.github/workflows/csv-guard.yml`](.github/workflows/csv-guard.yml)):

```yaml
- name: Gate CSV export
  run: python -m csv_export_guard exports/daily_orders.csv --baseline baselines/orders.csv --key-col order_id --json-out qa_report.json
```

---

## $95 · 48-Hour Done-for-You CSV/Excel QA Deployment (Fixed Scope)

Need this validator wired directly into your daily CSV/ERP/BI export pipeline without spending engineering hours?

| Stage | What Changes |
|---|---|
| **Before** | Silent UTF-8 BOM bytes (`0xEF 0xBB 0xBF`), dropped columns, duplicate primary keys, or sudden 40% row drops slip into production imports. |
| **After (48h Delivery)** | Deterministic Python CLI + GitHub Actions / cron gate + custom baseline & schema ruleset outputting privacy-safe JSON reports. |

**Fixed Deliverables**:
- Custom schema/key/BOM configuration & CI workflow tailored to your anonymized sample
- 100% passing `pytest` verification suite
- **1 explicit acceptance benchmark** (reproducing defects on your sample and passing clean exports) + **1 free revision**

- **Order / Inquire ($95 Fixed Scope, 48h)**: https://www.fiverr.com/s/yedxPre
- **Ko-fi Shop / Direct PayPal Checkout (0% Fee · $15 Pro Kit / $49 4-Kit Bundle)**: https://ko-fi.com/wugexu/shop
- **Gumroad Self-Serve Kits**: [CSV Export Guard Pro Kit ($15)](https://chatterbox457.gumroad.com/l/zdpif) · [Complete 4-Kit Bundle ($49 · Save $38)](https://chatterbox457.gumroad.com/l/jcahyn)
- **Live Browser Validator (Zero Uploads)**: https://wuge-xu.github.io/csv-guard.html
