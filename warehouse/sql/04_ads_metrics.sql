-- Layer 4: ADS (Application Data Service / 业务看板与 AI 问数指标层)
-- Uses CTEs, multi-table JOINs, and analytical window functions (rolling 7-day avg & DoD growth).

CREATE OR REPLACE TABLE ads_region_kpi_summary AS
SELECT
    region_code,
    region_name,
    SUM(total_orders) AS total_orders,
    SUM(completed_orders) AS completed_orders,
    SUM(returned_orders) AS returned_orders,
    ROUND(SUM(gmv_amount), 2) AS gmv_amount,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(
        CASE WHEN SUM(fulfilled_orders) > 0
             THEN SUM(on_time_orders) * 100.0 / SUM(fulfilled_orders)
             ELSE 0 END,
        2
    ) AS on_time_rate_pct,
    ROUND(
        CASE WHEN SUM(fulfilled_orders) > 0
             THEN SUM(returned_orders) * 100.0 / SUM(fulfilled_orders)
             ELSE 0 END,
        2
    ) AS return_rate_pct
FROM dws_daily_region_category
GROUP BY region_code, region_name
ORDER BY net_revenue DESC;

CREATE OR REPLACE TABLE ads_daily_region_trend AS
WITH daily_agg AS (
    SELECT
        order_date,
        region_code,
        region_name,
        SUM(total_orders) AS total_orders,
        ROUND(SUM(gmv_amount), 2) AS gmv_amount,
        ROUND(SUM(net_revenue), 2) AS net_revenue
    FROM dws_daily_region_category
    GROUP BY order_date, region_code, region_name
)
SELECT
    order_date,
    region_code,
    region_name,
    total_orders,
    gmv_amount,
    net_revenue,
    ROUND(
        AVG(net_revenue) OVER (
            PARTITION BY region_code
            ORDER BY order_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_7d_net_revenue,
    LAG(net_revenue) OVER (PARTITION BY region_code ORDER BY order_date) AS prev_day_net_revenue,
    ROUND(
        CASE
            WHEN LAG(net_revenue) OVER (PARTITION BY region_code ORDER BY order_date) > 0
            THEN (net_revenue - LAG(net_revenue) OVER (PARTITION BY region_code ORDER BY order_date)) * 100.0
                 / LAG(net_revenue) OVER (PARTITION BY region_code ORDER BY order_date)
            ELSE NULL
        END,
        2
    ) AS dod_growth_pct
FROM daily_agg
ORDER BY region_code, order_date;
