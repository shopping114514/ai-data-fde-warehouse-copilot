"""
Conservation Reconciliation Checker (ADR-0002).
Verifies row-count conservation (ODS == DWD + Quarantine) and financial conservation (DWD == ADS).
"""

import duckdb


def run_reconciliation(con: duckdb.DuckDBPyConnection) -> dict:
    ods_count = con.execute("SELECT COUNT(*) FROM ods_orders_raw").fetchone()[0]
    dwd_valid_count = con.execute("SELECT COUNT(*) FROM dwd_order_fact").fetchone()[0]
    quarantine_count = con.execute("SELECT COUNT(*) FROM dwd_order_quarantine").fetchone()[0]

    dwd_gmv = round(con.execute("SELECT COALESCE(SUM(order_amount), 0) FROM dwd_order_fact").fetchone()[0], 2)
    ads_gmv = round(con.execute("SELECT COALESCE(SUM(gmv_amount), 0) FROM ads_region_kpi_summary").fetchone()[0], 2)

    dwd_net = round(
        con.execute("SELECT COALESCE(SUM(CASE WHEN order_status = 'COMPLETED' THEN order_amount ELSE 0 END), 0) FROM dwd_order_fact").fetchone()[0],
        2,
    )
    ads_net = round(con.execute("SELECT COALESCE(SUM(net_revenue), 0) FROM ads_region_kpi_summary").fetchone()[0], 2)

    quarantine_breakdown = dict(
        con.execute("SELECT reject_reason, COUNT(*) FROM dwd_order_quarantine GROUP BY reject_reason ORDER BY reject_reason").fetchall()
    )

    row_conserved = ods_count == (dwd_valid_count + quarantine_count)
    gmv_conserved = abs(dwd_gmv - ads_gmv) < 0.01
    net_conserved = abs(dwd_net - ads_net) < 0.01

    return {
        "ods_count": ods_count,
        "dwd_valid_count": dwd_valid_count,
        "quarantine_count": quarantine_count,
        "quarantine_breakdown": quarantine_breakdown,
        "row_conserved": row_conserved,
        "dwd_gmv": dwd_gmv,
        "ads_gmv": ads_gmv,
        "gmv_conserved": gmv_conserved,
        "dwd_net_revenue": dwd_net,
        "ads_net_revenue": ads_net,
        "net_conserved": net_conserved,
        "all_passed": row_conserved and gmv_conserved and net_conserved,
    }
