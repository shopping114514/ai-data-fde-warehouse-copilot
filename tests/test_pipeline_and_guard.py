import pathlib
import sys
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402
from app.sql_guard import validate_and_scope_sql  # noqa: E402
from eval_harness.run_harness import run_harness  # noqa: E402
from warehouse.etl_pipeline import run_etl  # noqa: E402

client = TestClient(app)


def test_etl_idempotency_and_conservation():
    r1 = run_etl(batch_id="BATCH-TEST-01", regenerate_raw=False)["reconciliation"]
    r2 = run_etl(batch_id="BATCH-TEST-02", regenerate_raw=False)["reconciliation"]
    assert r1["all_passed"] is True
    assert r2["all_passed"] is True
    assert r1["ods_count"] == r2["ods_count"] == 376
    assert r1["dwd_valid_count"] == r2["dwd_valid_count"] == 360
    assert r1["quarantine_count"] == r2["quarantine_count"] == 16
    assert r1["dwd_gmv"] == r2["ads_gmv"]
    assert r1["dwd_net_revenue"] == r2["ads_net_revenue"]


def test_sql_guard_blocks_writes_and_injections():
    for bad in [
        "DROP TABLE dwd_order_fact",
        "DELETE FROM dwd_order_fact",
        "UPDATE dwd_order_fact SET order_amount = 1",
        "SELECT * FROM ads_region_kpi_summary; DROP TABLE dim_region",
        "SELECT * FROM ads_region_kpi_summary -- bypass",
    ]:
        res = validate_and_scope_sql(bad, "ADMIN")
        assert res.allowed is False
        assert res.http_status == 400


def test_sql_guard_enforces_rls_and_limit():
    g_east = validate_and_scope_sql("SELECT * FROM ads_region_kpi_summary", "EAST_MGR")
    assert g_east.allowed is True
    assert "region_code = 'EAST'" in g_east.safe_sql
    assert "LIMIT 100" in g_east.safe_sql

    g_cross = validate_and_scope_sql("SELECT * FROM ads_region_kpi_summary WHERE region_code = 'SOUTH'", "EAST_MGR")
    assert g_cross.allowed is False
    assert g_cross.http_status == 403


def test_health_and_metrics_rls():
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["reconciliation_passed"] is True

    m_east = client.get("/api/metrics", headers={"X-Role": "EAST_MGR"})
    assert m_east.status_code == 200
    rows = m_east.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["region_code"] == "EAST"


def test_all_25_eval_harness_cases_pass():
    rep = run_harness()
    assert rep["passed_cases"] == 25
    assert rep["pass_rate_pct"] == 100.0
