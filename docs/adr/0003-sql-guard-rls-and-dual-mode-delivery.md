# ADR-0003: Deterministic SQL Guard, Row-Level Security, and Dual-Track Container Verification

- **Status**: Accepted
- **Date**: 2026-12-31

## Context

In enterprise AI+Data deployments, letting an LLM execute arbitrary SQL directly against a warehouse risks destructive DDL/DML statements, full-table scans without row limits, metric hallucination, and cross-region data leaks. Meanwhile, delivery engineers must ship reproducible container and Kubernetes manifests plus operational troubleshooting SOPs.

## Decision

1. **Deterministic SQL Guard & RLS (`app/sql_guard.py`)**: Enforce in code (never via prompt-only instructions) that every query is a single read-only `SELECT`/`WITH` statement, block all DDL/DML/comment injection patterns, auto-cap results with `LIMIT`, and enforce role-based Row-Level Security (`ADMIN` full access; `EAST_MGR` restricted to `region_code = 'EAST'`; `SOUTH_MGR` restricted to `region_code = 'SOUTH'`, returning HTTP `403` on explicit cross-region attempts).
2. **Dual-Track Container & K8s Delivery**: Ship standard `Dockerfile`, `docker-compose.yml`, `k8s/` manifests (`ConfigMap`, `Deployment`, `Service`), and `DEPLOY_AND_TROUBLESHOOTING_SOP.md`, backed by a GitHub Actions workflow (`.github/workflows/ci.yml`) that runs `pytest`, `eval_harness`, `docker build`, and container `/api/health` smoke checks on Linux runners (in addition to local Docker Desktop verification once installed).

## Alternatives Considered

1. **Prompt-only security instructions**:
   - Pros: Faster to prototype.
   - Cons: Easily bypassed by prompt injection and unacceptable for enterprise FDE delivery.

## Consequences

- **Positive**: 100% deterministic block rate on write operations and cross-region violations in the 25-case Eval Harness; container and K8s delivery artifacts are CI-verified on Linux.
- **Negative**: Users must pass a role header/selector (`ADMIN` / `EAST_MGR` / `SOUTH_MGR`) in API and UI requests.
