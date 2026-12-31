# ADR-0001: DuckDB for Local OLAP Warehouse + SQLite FTS5 for Ontology/KB Retrieval

- **Status**: Accepted
- **Date**: 2026-12-31

## Context

`ai-data-fde-warehouse-copilot` must demonstrate an authentic four-layer star-schema warehouse (`ODS → DWD → DWS → ADS`) with complex SQL (multi-table JOINs, CTEs, window functions for rolling/YoY metrics) alongside full-text retrieval over business metric definitions and troubleshooting SOPs, while remaining zero-ops to clone and run on a reviewer's laptop or inside a single Docker container.

## Decision

Use **DuckDB** as the embedded analytical warehouse engine for all four layers and SQL execution, paired with **SQLite FTS5** for exact-keyword + full-text retrieval over the semantic ontology and business knowledge-base documents.

## Alternatives Considered

1. **PostgreSQL**:
   - Pros: Closest to enterprise production OLTP/small-DW deployments.
   - Cons: Requires provisioning and maintaining a separate database daemon, increasing friction for local reviewer execution.
2. **SQLite only**:
   - Pros: Single embedded engine built into Python stdlib.
   - Cons: Lacks native analytical columnar performance and direct CSV/Parquet OLAP ergonomics expected in modern data-warehouse demos.

## Consequences

- **Positive**: Full ANSI analytical SQL support (window functions, CTEs, `QUALIFY`, direct CSV/Parquet ingestion) with zero external daemon setup; cleanly packages into a single lightweight Docker container.
- **Negative**: Single-writer concurrency model is not meant for high-concurrency multi-tenant production OLTP, which is out of scope for an FDE analytical delivery prototype.
