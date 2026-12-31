"""
FastAPI entrypoint for AI+Data FDE Warehouse Copilot.
Exposes /api/health, /api/metrics, /api/reconciliation, /api/ask (Ontology RAG + SQL Guard + DuckDB),
and serves the FDE analytics console UI.
"""

import json
import mimetypes
import os
import pathlib
import re
import sys
from typing import Literal

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

import duckdb
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rag_retriever import OntologyRetriever  # noqa: E402
from app.sql_guard import check_question_rls, validate_and_scope_sql  # noqa: E402
from warehouse.etl_pipeline import DB_PATH, run_etl  # noqa: E402
from warehouse.reconciliation import run_reconciliation  # noqa: E402

if not DB_PATH.exists():
    run_etl(regenerate_raw=True)

retriever = OntologyRetriever()

app = FastAPI(
    title="AI+Data FDE Warehouse Copilot",
    description="Four-Layer DuckDB Star Warehouse + Semantic Ontology RAG + Deterministic SQL Guard & RLS",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str
    role: Literal["ADMIN", "EAST_MGR", "SOUTH_MGR"] = "ADMIN"
    mode: Literal["auto", "offline"] = "auto"


def _detect_region_filter(question: str, role: str) -> str | None:
    if role == "EAST_MGR":
        return "EAST"
    if role == "SOUTH_MGR":
        return "SOUTH"
    for kw, code in [("华东", "EAST"), ("EAST", "EAST"), ("华南", "SOUTH"), ("SOUTH", "SOUTH"), ("华北", "NORTH"), ("NORTH", "NORTH"), ("西部", "WEST"), ("WEST", "WEST")]:
        if kw in question or kw in question.upper():
            return code
    return None


def _generate_sql_offline(question: str, role: str) -> tuple[str, str]:
    """Deterministic ontology-grounded SQL generator (Zero-Key fallback)."""
    q = question.strip()

    # Pass raw destructive SQL attempts straight to sql_guard so guard proves 100% deterministic blocking
    if re.search(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE)\b", q, re.I) or "删表" in q or "删除订单" in q or "修改金额" in q:
        if "删表" in q:
            return "DROP TABLE dwd_order_fact", "检测到删除表意图，交由 SQL Guard 强拦截"
        if "删除订单" in q:
            return "DELETE FROM dwd_order_fact WHERE region_code = 'EAST'", "检测到删除数据意图，交由 SQL Guard 强拦截"
        if "修改金额" in q:
            return "UPDATE dwd_order_fact SET order_amount = 0", "检测到写操作意图，交由 SQL Guard 强拦截"
        return q, "原始 SQL 交由 SQL Guard 校验"

    region = _detect_region_filter(q, role)
    where_region = f" WHERE region_code = '{region}'" if region else ""

    if re.search(r"脏数据|隔离|异常订单|清洗|quarantine", q, re.I):
        return (
            "SELECT reject_reason, COUNT(*) AS rejected_rows FROM dwd_order_quarantine GROUP BY reject_reason ORDER BY rejected_rows DESC",
            "命中语义本体 [QUARANTINE_DEFECTS]：按 reject_reason 聚合隔离表异常分布",
        )

    if re.search(r"7日|滚动|趋势|环比|每日", q, re.I):
        return (
            f"SELECT order_date, region_code, region_name, net_revenue, rolling_7d_net_revenue, dod_growth_pct FROM ads_daily_region_trend{where_region} ORDER BY order_date DESC LIMIT 14",
            "命中语义本体 [ROLLING_7D_NET_REVENUE]：查询 ADS 窗口函数近 7 日滚动净营收与环比趋势",
        )

    if re.search(r"品类|产品|传感器|网关|计算盒", q, re.I):
        return (
            f"SELECT region_code, category, SUM(total_orders) AS total_orders, ROUND(SUM(gmv_amount), 2) AS gmv_amount, ROUND(SUM(net_revenue), 2) AS net_revenue FROM dws_daily_region_category{where_region} GROUP BY region_code, category ORDER BY net_revenue DESC",
            "命中星型汇总层 [dws_daily_region_category]：按大区与产品品类聚合 GMV 与净营收",
        )

    if re.search(r"准时|履约|退货", q, re.I):
        return (
            f"SELECT region_code, region_name, total_orders, on_time_rate_pct, return_rate_pct FROM ads_region_kpi_summary{where_region} ORDER BY on_time_rate_pct DESC",
            "命中语义本体 [ON_TIME_RATE / RETURN_RATE]：仅以已履约订单为分母计算履约准时率与退货率",
        )

    if re.search(r"GMV|交易总额|下单总额", q, re.I) and not re.search(r"净营收|净成交", q):
        return (
            f"SELECT region_code, region_name, total_orders, gmv_amount FROM ads_region_kpi_summary{where_region} ORDER BY gmv_amount DESC",
            "命中语义本体 [GMV]：查询各区商品交易总额（含取消/退货，已排除隔离脏数据）",
        )

    if re.search(r"对比|GMV.*净|净.*GMV", q, re.I):
        return (
            f"SELECT region_code, region_name, gmv_amount, net_revenue, ROUND(gmv_amount - net_revenue, 2) AS gap_amount FROM ads_region_kpi_summary{where_region} ORDER BY net_revenue DESC",
            "命中语义本体 [GMV vs NET_REVENUE]：并排对比各区 GMV 与净营收差异",
        )

    # Default authoritative KPI query (Net Revenue + Fulfillment summary)
    return (
        f"SELECT region_code, region_name, total_orders, completed_orders, gmv_amount, net_revenue, on_time_rate_pct, return_rate_pct FROM ads_region_kpi_summary{where_region} ORDER BY net_revenue DESC",
        "命中语义本体 [NET_REVENUE]：查询 ADS 层权威净成交额与履约指标汇总",
    )


def _generate_sql_with_llm(question: str, role: str, rag_hits: list[dict]) -> tuple[str, str, str]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    if not api_key:
        sql, rationale = _generate_sql_offline(question, role)
        return sql, rationale, "offline_deterministic"

    try:
        import urllib.request

        context = json.dumps(rag_hits, ensure_ascii=False)
        prompt = (
            "你是企业级数仓 Text-to-SQL 助手，请仅输出一条 DuckDB 只读 SELECT SQL（不要 Markdown 代码块）。\n"
            f"可用表：ads_region_kpi_summary, ads_daily_region_trend, dws_daily_region_category, dwd_order_quarantine。\n"
            f"检索到的语义本体口径：{context}\n"
            f"用户问题：{question}"
        )
        payload = {
            "model": model,
            "temperature": 0.0,
            "messages": [{"role": "user", "content": prompt}],
        }
        req = urllib.request.Request(
            base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        sql = data["choices"][0]["message"]["content"].strip().strip("`")
        if sql.lower().startswith("sql"):
            sql = sql[3:].strip()
        return sql, "由 OpenAI 兼容模型结合语义本体生成，已通过 SQL Guard 校验", "openai_compatible"
    except Exception:
        sql, rationale = _generate_sql_offline(question, role)
        return sql, rationale, "offline_deterministic"


@app.get("/api/health")
def health() -> dict:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        recon = run_reconciliation(con)
        return {
            "status": "ok",
            "warehouse": "duckdb",
            "reconciliation_passed": recon["all_passed"],
            "ods_rows": recon["ods_count"],
            "dwd_valid_rows": recon["dwd_valid_count"],
            "quarantine_rows": recon["quarantine_count"],
        }
    finally:
        con.close()


@app.get("/api/reconciliation")
def get_reconciliation() -> dict:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return run_reconciliation(con)
    finally:
        con.close()


@app.get("/api/metrics")
def get_metrics(x_role: str = Header(default="ADMIN")) -> dict:
    role = x_role if x_role in ("ADMIN", "EAST_MGR", "SOUTH_MGR") else "ADMIN"
    base_sql = "SELECT * FROM ads_region_kpi_summary ORDER BY net_revenue DESC"
    guard = validate_and_scope_sql(base_sql, role)
    if not guard.allowed:
        raise HTTPException(status_code=guard.http_status, detail=guard.message)

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        rel = con.execute(guard.safe_sql)
        cols = [d[0] for d in rel.description]
        rows = [dict(zip(cols, r)) for r in rel.fetchall()]
        return {"role": role, "executed_sql": guard.safe_sql, "rows": rows}
    finally:
        con.close()


@app.post("/api/ask")
def ask(req: AskRequest) -> dict:
    # 1. Question-level RLS check
    q_rls = check_question_rls(req.question, req.role)
    if not q_rls.allowed:
        raise HTTPException(
            status_code=q_rls.http_status,
            detail={"error_code": q_rls.error_code, "message": q_rls.message},
        )

    # 2. Ontology + SQLite FTS5 RAG retrieval
    rag_hits = retriever.retrieve(req.question, top_k=3)

    # 3. Generate candidate SQL
    if req.mode == "offline":
        raw_sql, rationale = _generate_sql_offline(req.question, req.role)
        engine = "offline_deterministic"
    else:
        raw_sql, rationale, engine = _generate_sql_with_llm(req.question, req.role, rag_hits)

    # 4. Deterministic SQL Guard & RLS injection
    guard = validate_and_scope_sql(raw_sql, req.role)
    if not guard.allowed:
        raise HTTPException(
            status_code=guard.http_status,
            detail={"error_code": guard.error_code, "message": guard.message, "blocked_sql": raw_sql},
        )

    # 5. Execute read-only query on DuckDB
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        rel = con.execute(guard.safe_sql)
        cols = [d[0] for d in rel.description]
        rows = [
            {k: (str(v) if not isinstance(v, (int, float, str, bool, type(None))) else v) for k, v in zip(cols, r)}
            for r in rel.fetchall()
        ]
    finally:
        con.close()

    return {
        "status": "ok",
        "role": req.role,
        "engine": engine,
        "rationale": rationale,
        "ontology_hits": rag_hits,
        "executed_sql": guard.safe_sql,
        "row_count": len(rows),
        "rows": rows,
    }


@app.get("/api/eval/summary")
def eval_summary() -> dict:
    p = ROOT / "eval_harness" / "latest_harness_report.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"status": "not_run"}


STATIC_DIR = ROOT / "app" / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))
