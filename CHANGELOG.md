# Changelog

All notable changes, live E2E test results, container verification, and fixes for **AI+Data FDE Warehouse Copilot** are documented in this file.

## [v1.1.0] - 2026-12-31

### Changed (UI Design Workflow Refactor)
- **Editorial Data Studio Light + Dark Toggle**: Replaced dark-slate nested KPI cards with a flat Pure Neutral Studio light palette (`#fafafa` / `#ffffff` / `#18181b`) and a one-click Light/Dark theme switcher.
- **Flat ADS Ledger Table with Proportional Conversion Bars**: Upgraded the regional KPI section to a crisp tabular-numerals ledger table (`toFixed(2)` decimal alignment across currency and percentage columns) featuring inline Net Revenue / GMV conversion ratio bars.
- **Segmented RLS Role Switcher & Lucide SVGs**: Replaced dropdown + emojis with a segmented `ADMIN / EAST_MGR / SOUTH_MGR` control and unified 1.65px stroke Lucide-style inline SVG icons across all query chips.
- **Emil Design Eng Motion & Sonner Toasts**: Applied explicit-property transitions (`cubic-bezier(0.23, 1, 0.32, 1)`), active press scale, `prefers-reduced-motion`, and Sonner-style toast feedback for role switching and security guard blocks.

### Verified
- Verified live interactive query execution (`GMV vs Net Revenue` ontology RAG + safe SQL + result table) via Playwright + Chrome at 1440×900 (`docs/preview_fde_console.png`).

## [v1.0.0] - 2026-12-31

### Added
- **Four-Layer Star-Schema Warehouse (`warehouse/`)**: Built an idempotent DuckDB pipeline (`ODS → DWD + Quarantine → DWS → ADS`) over 376 regional supply-chain orders (including 16 intentionally injected dirty records across duplicates, negative amounts, missing foreign keys, and invalid status codes).
- **Conservation Reconciliation (`warehouse/reconciliation.py`)**: Enforces post-ETL row conservation (`ODS 376 = DWD 360 + Quarantine 16`) and financial conservation (`GMV = 2,497,596.33`, `Net Revenue = 2,082,593.46`) down to the cent, with batch audit logging.
- **Business Semantic Ontology + SQLite FTS5 RAG (`ontology/`, `app/rag_retriever.py`)**: Explicitly defines canonical KPI formulas (`GMV` vs. `Net Revenue`, `On-Time Fulfillment Rate`, `Return Rate`, `Rolling 7-Day Net Revenue`) and prevents metric-definition drift.
- **Deterministic SQL Guard & Row-Level Security (`app/sql_guard.py`)**: Code-enforced read-only `SELECT`/`WITH` validation, automatic `LIMIT 100`, DDL/DML/comment-injection blocking (HTTP 400), and role-scoped RLS (`ADMIN` / `EAST_MGR` / `SOUTH_MGR`, returning HTTP 403 on cross-region access).
- **FDE Delivery & Operations Kit (`deploy/`, `.github/workflows/ci.yml`)**: Added `Dockerfile`, `docker-compose.yml`, Kubernetes manifests (`ConfigMap`, `Deployment`, `Service`), Linux/Docker/K8s troubleshooting SOP, and GitHub Actions CI.
- **Living Architecture Docs**: Added `GLOSSARY.md` and 3 ADRs (`docs/adr/0001`–`0003`).

### Improved
- **Windows Static MIME Hygiene (`app/main.py`)**: Explicitly registered `.js -> application/javascript` and `.css -> text/css` to prevent Windows registry MIME overrides on local static serving.
- **Console Visual Verification**: Added live FDE console preview screenshot (`docs/preview_fde_console.png`) to `README.md`.

### Verification
- `python warehouse/etl_pipeline.py`: `all_passed=True` (`ODS=376 = DWD(360) + Quarantine(16)`), idempotent on repeat execution.
- `pytest -v`: **5/5** passed (ETL idempotency, conservation, SQL guard write/injection blocks, RLS scoping, 25-case Eval Harness).
- `python eval_harness/run_harness.py`: **25/25 (100.0%)** passed (`kpi_ontology: 6/6`, `star_join_window: 5/5`, `data_quality: 3/3`, `rls_isolation: 6/6`, `security_guard: 5/5`).
- **Local Docker Desktop Build & Smoke Test**: Built `ai-data-fde-warehouse-copilot:1.0` on Docker 29.10.2 (WSL2), ran container on port 8001, and verified `GET /api/health` returned `{"status":"ok","warehouse":"duckdb","reconciliation_passed":true,"ods_rows":376,"dwd_valid_rows":360,"quarantine_rows":16}`.
- **Live HTTP E2E & Browser Visual QA (`http://127.0.0.1:8001`)**: Verified all 8 live API checks (including `EAST_MGR` 403 cross-region block and `DROP TABLE` 400 block) and confirmed clean KPI dashboard rendering.
