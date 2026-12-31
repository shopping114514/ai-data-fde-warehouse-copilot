-- Layer 3: DWS (Data Warehouse Summary / 星型维度与轻度汇总层)

CREATE OR REPLACE TABLE dim_date AS
SELECT DISTINCT
    order_date AS date_key,
    EXTRACT(YEAR FROM order_date) AS year_num,
    EXTRACT(MONTH FROM order_date) AS month_num,
    EXTRACT(DAY FROM order_date) AS day_num,
    STRFTIME(order_date, '%Y-%m') AS year_month,
    CASE WHEN EXTRACT(ISODOW FROM order_date) IN (6, 7) THEN 1 ELSE 0 END AS is_weekend
FROM dwd_order_fact
ORDER BY order_date;

CREATE OR REPLACE TABLE dws_daily_region_category AS
SELECT
    f.order_date,
    f.region_code,
    r.region_name,
    p.category,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN f.order_status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed_orders,
    SUM(CASE WHEN f.order_status = 'RETURNED' THEN 1 ELSE 0 END) AS returned_orders,
    SUM(CASE WHEN f.order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_orders,
    SUM(CASE WHEN f.order_status IN ('COMPLETED', 'RETURNED') THEN 1 ELSE 0 END) AS fulfilled_orders,
    SUM(f.is_on_time) AS on_time_orders,
    ROUND(SUM(f.order_amount), 2) AS gmv_amount,
    ROUND(SUM(CASE WHEN f.order_status = 'COMPLETED' THEN f.order_amount ELSE 0 END), 2) AS net_revenue
FROM dwd_order_fact f
JOIN dim_region r ON f.region_code = r.region_code
JOIN dim_product p ON f.product_id = p.product_id
GROUP BY f.order_date, f.region_code, r.region_name, p.category;
