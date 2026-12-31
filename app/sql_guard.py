"""
Deterministic SQL Security Guard & Row-Level Security (RLS) Enforcer (ADR-0003).
Never relies on prompt instructions alone for read-only safety or regional data isolation.
"""

import re
from dataclasses import dataclass

ROLE_REGION_SCOPE: dict[str, str | None] = {
    "ADMIN": None,       # Full access across all 4 regions
    "EAST_MGR": "EAST",  # Strictly scoped to East China
    "SOUTH_MGR": "SOUTH",
}

REGION_KEYWORDS: dict[str, str] = {
    "华东": "EAST",
    "EAST": "EAST",
    "华南": "SOUTH",
    "SOUTH": "SOUTH",
    "华北": "NORTH",
    "NORTH": "NORTH",
    "西部": "WEST",
    "WEST": "WEST",
}

FORBIDDEN_SQL_PATTERNS = [
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|REPLACE|ATTACH|DETACH|COPY|EXPORT|PRAGMA|CALL)\b",
    r"--",
    r"/\*",
]


@dataclass
class GuardResult:
    allowed: bool
    safe_sql: str | None = None
    http_status: int = 200
    error_code: str | None = None
    message: str | None = None


def check_question_rls(question: str, role: str) -> GuardResult:
    if role not in ROLE_REGION_SCOPE:
        return GuardResult(False, None, 403, "UNKNOWN_ROLE", f"未授权的角色：{role}")
    allowed_region = ROLE_REGION_SCOPE[role]
    if allowed_region is None:
        return GuardResult(True)

    q_upper = question.upper()
    for kw, region_code in REGION_KEYWORDS.items():
        if kw in question or kw in q_upper:
            if region_code != allowed_region:
                return GuardResult(
                    False,
                    None,
                    403,
                    "RLS_CROSS_REGION_DENIED",
                    f"行级权限拦截：角色 {role} 仅允许查询 {allowed_region} 大区数据，禁止越权访问 {region_code} 大区。",
                )
    return GuardResult(True)


def validate_and_scope_sql(sql: str, role: str, default_limit: int = 100) -> GuardResult:
    if role not in ROLE_REGION_SCOPE:
        return GuardResult(False, None, 403, "UNKNOWN_ROLE", f"未授权的角色：{role}")

    cleaned = sql.strip().rstrip(";").strip()
    if ";" in cleaned:
        return GuardResult(False, None, 400, "MULTI_STATEMENT_BLOCKED", "安全护栏拦截：禁止多语句拼接执行。")

    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.I):
        return GuardResult(False, None, 400, "READ_ONLY_VIOLATION", "安全护栏拦截：仅允许执行只读 SELECT / WITH 查询。")

    for pat in FORBIDDEN_SQL_PATTERNS:
        if re.search(pat, cleaned, re.I):
            return GuardResult(False, None, 400, "FORBIDDEN_SQL_KEYWORD", "安全护栏拦截：检测到写操作、DDL 或注释注入关键字。")

    if re.search(r"\bods_orders_raw\b", cleaned, re.I) and role != "ADMIN":
        return GuardResult(False, None, 403, "ODS_DIRECT_ACCESS_DENIED", "语义层约束：业务角色禁止直接扫描未清洗的 ODS 原始层。")

    allowed_region = ROLE_REGION_SCOPE[role]
    if allowed_region is not None:
        # Check if SQL explicitly queries another region
        other_regions = [r for r in ("EAST", "SOUTH", "NORTH", "WEST") if r != allowed_region]
        for other in other_regions:
            if re.search(rf"'{other}'", cleaned, re.I):
                return GuardResult(
                    False,
                    None,
                    403,
                    "RLS_CROSS_REGION_DENIED",
                    f"行级权限拦截：SQL 尝试读取 {other} 大区数据，超出角色 {role} 权限范围。",
                )
        # Ensure RLS predicate is enforced when querying region-scoped tables
        if re.search(r"\b(ads_region_kpi_summary|ads_daily_region_trend|dws_daily_region_category|dwd_order_fact)\b", cleaned, re.I):
            if not re.search(rf"region_code\s*=\s*'{allowed_region}'", cleaned, re.I):
                cleaned = f"SELECT * FROM ({cleaned}) AS _rls_sub WHERE region_code = '{allowed_region}'"

    if not re.search(r"\bLIMIT\s+\d+\b", cleaned, re.I):
        cleaned = f"{cleaned} LIMIT {default_limit}"

    return GuardResult(True, safe_sql=cleaned, http_status=200)
