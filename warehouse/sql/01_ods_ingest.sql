-- Layer 1: ODS (Operational Data Store / 贴源层)
-- Preserves 100% of raw landing records with batch metadata for full lineage.

CREATE OR REPLACE TABLE ods_orders_raw AS
SELECT
    ROW_NUMBER() OVER () AS raw_row_num,
    CAST(order_id AS VARCHAR) AS order_id,
    CAST(order_date AS VARCHAR) AS order_date,
    CAST(region_code AS VARCHAR) AS region_code,
    CAST(product_id AS VARCHAR) AS product_id,
    TRY_CAST(quantity AS INTEGER) AS quantity,
    TRY_CAST(order_amount AS DOUBLE) AS order_amount,
    CAST(order_status AS VARCHAR) AS order_status,
    CAST(promised_date AS VARCHAR) AS promised_date,
    CAST(delivered_date AS VARCHAR) AS delivered_date,
    '{{BATCH_ID}}' AS batch_id,
    CURRENT_TIMESTAMP AS ingested_at
FROM read_csv_auto('{{LANDING_DIR}}/orders_raw.csv', header=true, all_varchar=true);

CREATE OR REPLACE TABLE dim_region AS
SELECT * FROM read_csv_auto('{{LANDING_DIR}}/dim_region_seed.csv', header=true);

CREATE OR REPLACE TABLE dim_product AS
SELECT * FROM read_csv_auto('{{LANDING_DIR}}/dim_product_seed.csv', header=true);
