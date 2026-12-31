# 供应链履约指标口径与数据异常排查 SOP

## 1. 净营收（Net Revenue）与 GMV 的严格区分
- **净营收（Net Revenue）**仅计入 `order_status = 'COMPLETED'` 的已完成订单金额，必须排除退货（`RETURNED`）与取消（`CANCELLED`）订单。
- **GMV（商品交易总额）**统计所有通过 DWD 清洗的有效下单金额（包含取消与退货），用于衡量前端接单规模。
- 常见误区：业务提问“各区营收/净成交额”时，绝对不可用 `gmv_amount` 替代 `net_revenue`。

## 2. 脏数据隔离表（dwd_order_quarantine）排查规范
- 每次 ETL 跑完后，若 `dwd_order_quarantine` 出现新增记录，按 `reject_reason` 分类排查：
  - `DUPLICATE_ORDER_ID`：上游 ERP 重复推送同一订单号，保留首次入库记录，其余隔离。
  - `NEGATIVE_OR_ZERO_AMOUNT`：红冲单或金额异常，需联系上游财务系统核对。
  - `MISSING_FOREIGN_KEY`：大区编码或商品编码缺失，需核查主数据同步延迟。
  - `INVALID_STATUS_CODE`：上游新增未登记枚举值（如测试脏码），需更新字典或拦截测试单。

## 3. 行级权限（RLS）规范
- `ADMIN`：总部运营/数据工程师，可查看全部四个大区数据。
- `EAST_MGR`：华东大区主管，仅可查询 `region_code = 'EAST'`，尝试查询其他大区时由 `sql_guard.py` 拦截并返回 HTTP 403。
- `SOUTH_MGR`：华南大区主管，仅可查询 `region_code = 'SOUTH'`。
