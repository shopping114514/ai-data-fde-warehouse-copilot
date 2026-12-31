"""
Idempotent DuckDB ETL Pipeline Runner (ODS -> DWD/Quarantine -> DWS -> ADS) + Batch Audit Log.
"""

import datetime
import pathlib
import sys
import duckdb

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from warehouse.generate_raw_data import generate as generate_raw_data  # noqa: E402
from warehouse.reconciliation import run_reconciliation  # noqa: E402

DB_PATH = ROOT / "data" / "warehouse.duckdb"
SQL_DIR = ROOT / "warehouse" / "sql"
LANDING_DIR = ROOT / "data" / "raw_landing"


def run_etl(batch_id: str = "BATCH-20261231-01", regenerate_raw: bool = False) -> dict:
    if regenerate_raw or not (LANDING_DIR / "orders_raw.csv").exists():
        generate_raw_data()

    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS etl_batch_log (
                batch_id VARCHAR,
                executed_at TIMESTAMP,
                ods_rows INTEGER,
                dwd_valid_rows INTEGER,
                quarantine_rows INTEGER,
                reconciliation_passed BOOLEAN
            )
            """
        )

        sql_files = sorted(SQL_DIR.glob("*.sql"))
        landing_posix = LANDING_DIR.as_posix()
        for sf in sql_files:
            sql_text = sf.read_text(encoding="utf-8")
            sql_text = sql_text.replace("{{BATCH_ID}}", batch_id).replace("{{LANDING_DIR}}", landing_posix)
            con.execute(sql_text)

        recon = run_reconciliation(con)
        con.execute(
            "INSERT INTO etl_batch_log VALUES (?, ?, ?, ?, ?, ?)",
            [
                batch_id,
                datetime.datetime.now(datetime.timezone.utc),
                recon["ods_count"],
                recon["dwd_valid_count"],
                recon["quarantine_count"],
                recon["all_passed"],
            ],
        )
        return {"batch_id": batch_id, "db_path": str(DB_PATH), "reconciliation": recon}
    finally:
        con.close()


if __name__ == "__main__":
    res = run_etl(regenerate_raw=True)
    r = res["reconciliation"]
    print(f"[ETL DONE] batch={res['batch_id']} | ODS={r['ods_count']} = DWD({r['dwd_valid_count']}) + Quarantine({r['quarantine_count']})")
    print(f"[RECON] all_passed={r['all_passed']} | GMV={r['dwd_gmv']} == ADS_GMV={r['ads_gmv']} | NetRev={r['dwd_net_revenue']} == ADS_NetRev={r['ads_net_revenue']}")
    if not r["all_passed"]:
        sys.exit(1)
