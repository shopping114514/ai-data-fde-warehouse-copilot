# 更新日志（Changelog）

本文件记录 **AI+Data FDE Warehouse Copilot** 的全部版本迭代、测试验证与容器交付记录。

---

## [v1.1.0] - 2026-12-31

### 界面重构（按个人 17 库四步法 UI 工作流）
- **纯净编辑级数据工作室主题 + 一键深色切换**：去掉暗色嵌套卡片，升级为高对比度纯净浅色工作室主题（`#fafafa` / `#ffffff` / `#18181b`）与右上角一键深浅切换。
- **扁平 ADS 指标台账与净转化比例条**：将大区 KPI 卡片重构为等宽数字（`tabular-nums`、`toFixed(2)` 小数点纵向对齐）的扁平台账表，并内置净营收 / GMV 比例条形图。
- **分段式 RLS 角色切换器与统一 SVG 图标**：将下拉框与 Emoji 替换为分段式 `ADMIN / EAST_MGR / SOUTH_MGR` 权限切换条和统一 1.65px 描边 Lucide 风格内联 SVG 图标。
- **Emil Design Eng 动效与 Sonner 轻提示**：统一显式属性过渡（`cubic-bezier(0.23, 1, 0.32, 1)`）、按钮微压反馈、`prefers-reduced-motion` 以及角色切换/越权拦截轻提示。

### 验证结果
- Playwright + Chrome（1440×900）实测点击「对比 GMV 与净营收口径」：正确召回语义本体、展示安全重写 SQL 与结果表，已更新预览图 `docs/preview_fde_console.png`。

---

## [v1.0.0] - 2026-12-31

### 初始版本发布
- **DuckDB 四层星型数仓（`ODS → DWD/隔离表 → DWS → ADS`）**：模拟 376 条区域供应链履约原始订单（含重复单、负金额、缺外键、脏状态码 4 类共 16 条脏数据）；清洗层将异常记录全部分流至 `dwd_order_quarantine` 不静默丢弃。
- **幂等 ETL 与守恒对账（`warehouse/reconciliation.py`）**：重复执行 ETL 数据不翻倍，自动校验行数守恒（`ODS 376 = DWD 360 + 隔离 16`）与金额双守恒（GMV `2,497,596.33`、净营收 `2,082,593.46`）。
- **业务语义本体 + SQLite FTS5 RAG**：通过 `ontology/business_ontology.yaml` 显式区分 GMV 与净营收口径，结合 FTS5 全文检索防止 Text-to-SQL 口径飘移。
- **确定性 SQL Guard 与行级权限（RLS）**：代码层拦截所有写操作/DDL/多语句拼接/注释注入（返回 HTTP 400），自动追加 `LIMIT 100`，强制拦截 `EAST_MGR` / `SOUTH_MGR` 跨区越权查数（返回 HTTP 403）。
- **FDE 交付资产与架构文档**：配套 `GLOSSARY.md`、3 份 ADR、`Dockerfile`、`docker-compose.yml`、`k8s/` 清单、`DEPLOY_AND_TROUBLESHOOTING_SOP.md` 及 GitHub Actions CI。

### 优化与验证
- **Windows 静态资源 MIME 兼容**：在 `app/main.py` 显式注册 `.js -> application/javascript` 与 `.css -> text/css`。
- `pytest -v`：**5/5** 全过；`eval_harness/run_harness.py`：**25/25（100.0%）** 全过。
- **本机 Docker Desktop 实测通过**：成功构建 `ai-data-fde-warehouse-copilot:1.0` 镜像并启动容器，`/api/health` 返回 `reconciliation_passed: true`。
