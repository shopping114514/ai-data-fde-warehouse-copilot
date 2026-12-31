# ADR-0002: Quarantine Table Pattern and Conservation Reconciliation Over Silent Filtering

- **Status**: Accepted
- **Date**: 2026-12-31

## Context

Upstream operational exports routinely contain dirty records (duplicate order IDs, negative amounts, missing foreign keys, invalid status codes). Silently dropping invalid rows during `ODS → DWD` cleaning hides data-quality issues from business stakeholders and makes financial reconciliation impossible during FDE client handoff.

## Decision

Route every rejected raw record during `ODS → DWD` cleaning into an explicit **`dwd_order_quarantine`** table with `batch_id` and `reject_reason`, and run an automated **Conservation Reconciliation** check after every ETL batch enforcing:
1. `ODS_count == DWD_valid_count + Quarantine_count`
2. `DWD_valid_amount == ADS_total_amount`

## Alternatives Considered

1. **Silent `WHERE` filtering in DWD SQL**:
   - Pros: Simpler SQL and fewer tables.
   - Cons: Loses auditability; business teams cannot verify why dashboard totals differ from raw ERP exports.

## Consequences

- **Positive**: 100% audit trail from raw landing files to ADS dashboards; directly mirrors real-world FDE data-delivery sign-off standards; enables clear automated `pytest` assertions on batch idempotency and conservation.
- **Negative**: Slightly more SQL and schema management during DWD transformation and batch replay.
