-- Layer 2: DWD (Data Warehouse Detail / 明细清洗层 + Quarantine 隔离表)
-- Implements ADR-0002: Zero silent drops; every invalid record is routed to dwd_order_quarantine.

CREATE OR REPLACE TABLE _ods_classified AS
WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (PARTITION BY o.order_id ORDER BY o.raw_row_num) AS dup_rn,
        r.region_code AS matched_region,
        p.product_id AS matched_product
    FROM ods_orders_raw o
    LEFT JOIN dim_region r ON o.region_code = r.region_code
    LEFT JOIN dim_product p ON o.product_id = p.product_id
)
SELECT
    *,
    CASE
        WHEN dup_rn > 1 THEN 'DUPLICATE_ORDER_ID'
        WHEN order_amount IS NULL OR order_amount <= 0 THEN 'NEGATIVE_OR_ZERO_AMOUNT'
        WHEN matched_region IS NULL OR matched_product IS NULL THEN 'MISSING_FOREIGN_KEY'
        WHEN order_status NOT IN ('COMPLETED', 'RETURNED', 'CANCELLED') THEN 'INVALID_STATUS_CODE'
        ELSE NULL
    END AS reject_reason
FROM ranked;

CREATE OR REPLACE TABLE dwd_order_quarantine AS
SELECT
    raw_row_num,
    order_id,
    order_date,
    region_code,
    product_id,
    quantity,
    order_amount,
    order_status,
    reject_reason,
    batch_id,
    ingested_at
FROM _ods_classified
WHERE reject_reason IS NOT NULL;

CREATE OR REPLACE TABLE dwd_order_fact AS
SELECT
    order_id,
    CAST(order_date AS DATE) AS order_date,
    region_code,
    product_id,
    quantity,
    ROUND(order_amount, 2) AS order_amount,
    order_status,
    CAST(promised_date AS DATE) AS promised_date,
    CASE WHEN delivered_date IS NULL OR delivered_date = '' THEN NULL ELSE CAST(delivered_date AS DATE) END AS delivered_date,
    CASE
        WHEN order_status IN ('COMPLETED', 'RETURNED')
             AND delivered_date IS NOT NULL AND delivered_date <> ''
             AND CAST(delivered_date AS DATE) <= CAST(promised_date AS DATE)
        THEN 1 ELSE 0
    END AS is_on_time,
    batch_id
FROM _ods_classified
WHERE reject_reason IS NULL;

DROP TABLE _ods_classified;
