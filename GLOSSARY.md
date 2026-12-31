# Domain Glossary — AI+Data FDE Warehouse Copilot

> Pure domain vocabulary for the regional supply-chain & order fulfillment warehouse and AI analytics assistant. Implementation details belong in ADRs or specs, not here.

## Warehouse Layers（数仓四层架构）

- **ODS（Operational Data Store / 贴源层）**: Raw, unaltered landing records ingested from upstream operational files with batch metadata (`batch_id`, `ingested_at`). Never modified in place so every downstream discrepancy can be traced back to source.
- **DWD（Data Warehouse Detail / 明细层）**: Cleaned, deduplicated, and standardized transaction-level records (`dwd_order_fact`) joined with canonical reference codes.
- **Quarantine（异常隔离表）**: A companion detail table (`dwd_order_quarantine`) that captures every invalid raw record (duplicate order ID, negative amount, missing required foreign key, unknown status code) together with an explicit `reject_reason`, ensuring zero silent data loss.
- **DWS（Data Warehouse Summary / 轻度汇总层）**: Star-schema dimension tables (`dim_date`, `dim_region`, `dim_product`) and daily/regional/category rollup tables built from valid DWD records.
- **ADS（Application Data Service / 应用指标层）**: Business-facing KPI tables powering dashboards and AI queries, including period-over-period comparisons (MoM / YoY) and rolling 7-day metrics.

## Core Business Metrics & Semantic Ontology（核心业务指标与语义本体）

- **GMV（商品交易总额）**: Sum of gross order amounts across all placed orders (including cancelled or returned orders, excluding quarantined dirty records).
- **Net Revenue（净成交额 / 净营收）**: Sum of order amounts strictly for completed, non-returned orders (`order_status = 'COMPLETED'`). Distinct from GMV to prevent metric-definition drift in Text-to-SQL.
- **On-Time Fulfillment Rate（履约准时率）**: Percentage of shipped/completed orders delivered on or before the promised delivery timestamp.
- **Return Rate（退货率）**: Count (or amount) of returned orders divided by total fulfilled orders within the same period and region.
- **Business Ontology（业务知识本体 / 语义层）**: A canonical registry defining business entities, table relationships, authoritative KPI formulas, and prohibited column usages so AI-generated SQL adheres strictly to company metric definitions.

## Data Quality, Governance & Evaluation（质量、权限与评测）

- **Conservation Reconciliation（守恒对账）**: An automated post-ETL verification asserting two invariants: (1) `ODS row count == DWD valid row count + Quarantine row count`, and (2) `DWD valid gross amount == ADS aggregated gross amount`.
- **Row-Level Security / RLS（行级权限控制）**: Role-based data isolation enforced deterministically in code before SQL execution (e.g., an East-China regional manager can only query rows where `region_code = 'EAST'`, while cross-region queries are rejected or scoped).
- **SQL Guard（只读安全护栏）**: Deterministic pre-execution validator that permits only read-only `SELECT` statements, enforces row limits (`LIMIT`), blocks DDL/DML/injection patterns, and injects RLS predicates.
- **Eval Harness（自动化评测护栏）**: A repeatable benchmark suite measuring SQL executability rate, numeric KPI accuracy against ground-truth SQL, ontology adherence, and 100% unauthorized-access / write-operation block rate.
