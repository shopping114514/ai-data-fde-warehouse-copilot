"""
Deterministic generator for regional supply-chain & order fulfillment raw landing data.
Intentionally injects realistic enterprise dirty records so ODS -> DWD quarantine and
conservation reconciliation can be demonstrated and verified.
"""

import csv
import datetime
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANDING_DIR = ROOT / "data" / "raw_landing"
LANDING_DIR.mkdir(parents=True, exist_ok=True)

REGIONS = [
    ("EAST", "华东大区", "杭州中心仓", "张伟"),
    ("SOUTH", "华南大区", "深圳中心仓", "林敏"),
    ("NORTH", "华北大区", "北京中心仓", "王强"),
    ("WEST", "西部大区", "成都中心仓", "陈静"),
]

PRODUCTS = [
    ("PRD-101", "高精度工业温振传感器", "工业传感器", 1280.0),
    ("PRD-102", "边缘采集智能网关 Pro", "智能网关", 2450.0),
    ("PRD-103", "产线视觉边缘计算盒", "边缘计算盒", 4600.0),
    ("PRD-104", "无线压力变送器", "工业传感器", 890.0),
    ("PRD-105", "工业级 5G 数采网关", "智能网关", 3100.0),
]


def generate() -> dict:
    rng = random.Random(20261231)

    with (LANDING_DIR / "dim_region_seed.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["region_code", "region_name", "warehouse_hub", "regional_lead"])
        w.writerows(REGIONS)

    with (LANDING_DIR / "dim_product_seed.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "product_name", "category", "unit_price"])
        w.writerows(PRODUCTS)

    start_date = datetime.date(2026, 12, 1)
    rows: list[list] = []
    oid = 10001

    # 30 days x 12 valid orders/day = 360 clean base orders
    for day_offset in range(30):
        odate = start_date + datetime.timedelta(days=day_offset)
        for _ in range(12):
            region_code = rng.choices(
                ["EAST", "SOUTH", "NORTH", "WEST"], weights=[38, 28, 20, 14]
            )[0]
            prod = rng.choice(PRODUCTS)
            qty = rng.randint(1, 5)
            amount = round(prod[3] * qty * rng.uniform(0.92, 1.05), 2)
            status = rng.choices(
                ["COMPLETED", "RETURNED", "CANCELLED"], weights=[80, 11, 9]
            )[0]
            promised = odate + datetime.timedelta(days=3)
            if status == "CANCELLED":
                delivered = ""
            else:
                delay = rng.choices([0, 1, 2, 4, 5], weights=[40, 25, 18, 11, 6])[0]
                delivered = (odate + datetime.timedelta(days=delay)).isoformat()

            rows.append(
                [
                    f"ORD-{oid}",
                    odate.isoformat(),
                    region_code,
                    prod[0],
                    qty,
                    amount,
                    status,
                    promised.isoformat(),
                    delivered,
                ]
            )
            oid += 1

    # Inject 16 intentional dirty records across 4 classic enterprise defect classes:
    # 1) 4 Duplicate order IDs
    for dup in rows[:4]:
        rows.append(list(dup))
    # 2) 4 Negative or zero amounts
    for i in range(4):
        rows.append([f"ORD-BAD-AMT-{i+1}", "2026-12-15", "EAST", "PRD-101", 2, -350.0 * (i + 1), "COMPLETED", "2026-12-18", "2026-12-17"])
    # 3) 4 Missing foreign keys (empty region_code or product_id)
    for i in range(4):
        rc = "" if i % 2 == 0 else "SOUTH"
        pid = "PRD-102" if i % 2 == 0 else ""
        rows.append([f"ORD-BAD-FK-{i+1}", "2026-12-18", rc, pid, 1, 1280.0, "COMPLETED", "2026-12-21", "2026-12-20"])
    # 4) 4 Unknown status codes
    for i in range(4):
        rows.append([f"ORD-BAD-ST-{i+1}", "2026-12-20", "NORTH", "PRD-103", 1, 4600.0, "TEST_CORRUPTED", "2026-12-23", "2026-12-22"])

    with (LANDING_DIR / "orders_raw.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "order_id",
                "order_date",
                "region_code",
                "product_id",
                "quantity",
                "order_amount",
                "order_status",
                "promised_date",
                "delivered_date",
            ]
        )
        w.writerows(rows)

    return {"total_raw_rows": len(rows), "expected_valid": 360, "expected_quarantine": 16}


if __name__ == "__main__":
    stats = generate()
    print("[RAW DATA]", stats)
