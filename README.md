# AI+Data FDE Warehouse Copilot

面向企业客户现场交付的端到端 **AI + Data** 样板工程：从脏源数据接入、`ODS → DWD（含隔离表）→ DWS → ADS` 四层星型数仓与自动化守恒对账，到业务语义本体（Ontology）约束的 Text-to-SQL / RAG 问数、确定性 SQL 安全护栏与行级权限（RLS）、25 条 Eval Harness，以及 Docker / Kubernetes 交付清单与 Linux 排查 SOP。

![FDE Warehouse Copilot Console Preview](docs/preview_fde_console.png)

> 完整实测、Docker 容器冒烟校验与更新记录见 [CHANGELOG.md](CHANGELOG.md)。

## 核心能力与工程取舍

- **四层星型数仓 + 隔离表不静默丢弃（`ADR-0002`）**：模拟 376 条含重复单、负金额、缺外键、脏状态码的原始订单；清洗层将 16 条脏数据分流进 `dwd_order_quarantine` 并打标 `reject_reason`，每次 ETL 自动校验 `ODS == DWD + Quarantine` 与 `GMV / Net Revenue` 金额双守恒。
- **语义本体（`ontology/business_ontology.yaml`）+ SQLite FTS5 RAG**：显式区分 `GMV`（含退货/取消）与 `Net Revenue`（仅 `COMPLETED`），防止大模型写 SQL 时口径飘移。
- **确定性 SQL Guard + 行级权限（`ADR-0003`）**：代码层拦截所有写操作/DDL/多语句拼接/注释注入，自动追加 `LIMIT 100`，并强制隔离 `EAST_MGR` / `SOUTH_MGR` 跨区越权请求（返回 HTTP 403）。
- **25 条 Eval Harness + 容器化交付**：覆盖指标口径、星型联表、窗口函数 7 日滚动均值、脏数据排查、RLS 越权拦截与 SQL 注入拦截；配套 `Dockerfile`、`docker-compose.yml`、`k8s/` 清单与 [DEPLOY_AND_TROUBLESHOOTING_SOP.md](deploy/DEPLOY_AND_TROUBLESHOOTING_SOP.md)。

## 快速启动

```bash
pip install -r requirements.txt
# 1. 运行四层幂等 ETL 与守恒对账
python warehouse/etl_pipeline.py

# 2. 运行 pytest 单测与 25 条 Eval Harness
pytest -v
python eval_harness/run_harness.py

# 3. 本地启动 Web 控制台（http://127.0.0.1:8001）
uvicorn app.main:app --reload --port 8001

# 4. 或使用 Docker Compose 一键交付启动
cd deploy && docker compose up -d --build
```
