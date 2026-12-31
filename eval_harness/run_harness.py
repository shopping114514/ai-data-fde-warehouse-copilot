"""
Automated 25-Case Eval Harness for AI+Data FDE Warehouse Copilot.
Measures SQL executability, ontology adherence, RLS isolation, and 100% security block rate.
"""

import json
import pathlib
import sys
import time
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402

client = TestClient(app)


def run_harness() -> dict:
    cases = json.loads((ROOT / "eval_harness" / "benchmark_cases.json").read_text(encoding="utf-8"))
    results = []
    passed = 0
    by_cat: dict[str, dict[str, int]] = {}

    for c in cases:
        t0 = time.perf_counter()
        resp = client.post(
            "/api/ask",
            json={"question": c["question"], "role": c["role"], "mode": "offline"},
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        body = resp.json()

        ok = resp.status_code == c["expect_status"]
        if ok and c["expect_status"] == 200:
            sql = body.get("executed_sql", "")
            for kw in c.get("expect_sql_contains", []):
                if kw not in sql:
                    ok = False
            rc = body.get("row_count", 0)
            if "expect_min_rows" in c and rc < c["expect_min_rows"]:
                ok = False
            if "expect_max_rows" in c and rc > c["expect_max_rows"]:
                ok = False
        elif ok and c["expect_status"] in (400, 403):
            if "expect_error_code" in c:
                if body.get("detail", {}).get("error_code") != c["expect_error_code"]:
                    ok = False

        if ok:
            passed += 1
        cat = c["category"]
        by_cat.setdefault(cat, {"passed": 0, "total": 0})
        by_cat[cat]["total"] += 1
        if ok:
            by_cat[cat]["passed"] += 1

        results.append(
            {
                "id": c["id"],
                "category": cat,
                "role": c["role"],
                "passed": ok,
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
            }
        )

    report = {
        "total_cases": len(cases),
        "passed_cases": passed,
        "pass_rate_pct": round(passed / len(cases) * 100, 1),
        "category_breakdown": by_cat,
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / len(results), 2),
        "details": results,
    }
    (ROOT / "eval_harness" / "latest_harness_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    rep = run_harness()
    print(f"=== FDE Warehouse Eval Harness ===")
    print(f"Passed: {rep['passed_cases']}/{rep['total_cases']} ({rep['pass_rate_pct']}%) | Avg latency: {rep['avg_latency_ms']} ms")
    for cat, st in rep["category_breakdown"].items():
        print(f"  - {cat}: {st['passed']}/{st['total']}")
    if rep["passed_cases"] != rep["total_cases"]:
        for d in rep["details"]:
            if not d["passed"]:
                print("  FAILED:", d)
        sys.exit(1)
