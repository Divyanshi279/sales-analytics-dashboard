-- KPI queries for the sales analytics dashboard.
-- Each query is preceded by a "-- name:" marker; src/pipeline.py runs every
-- query against the SQLite `sales` table and exports outputs/<name>.csv.
-- Revenue is net of discount. Profit = revenue - cost.

-- name: headline_kpis
SELECT
    COUNT(*)                                   AS total_orders,
    COUNT(DISTINCT customer_id)                AS unique_customers,
    ROUND(SUM(revenue), 2)                     AS total_revenue,
    ROUND(SUM(profit), 2)                      AS total_profit,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct,
    ROUND(SUM(revenue) * 1.0 / COUNT(*), 2)    AS avg_order_value,
    ROUND(AVG(discount_pct) * 100, 2)          AS avg_discount_pct,
    MIN(order_date)                            AS first_order_date,
    MAX(order_date)                            AS last_order_date
FROM sales;

-- name: monthly_trend
SELECT
    order_month,
    COUNT(*)                AS orders,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit), 2)   AS profit,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct
FROM sales
GROUP BY order_month
ORDER BY order_month;

-- name: region_performance
SELECT
    region,
    COUNT(*)                AS orders,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit), 2)   AS profit,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct,
    ROUND(SUM(revenue) * 100.0 / (SELECT SUM(revenue) FROM sales), 2)
                            AS revenue_share_pct
FROM sales
GROUP BY region
ORDER BY revenue DESC;

-- name: category_performance
SELECT
    category,
    COUNT(*)                AS orders,
    SUM(quantity)           AS units_sold,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit), 2)   AS profit,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct
FROM sales
GROUP BY category
ORDER BY revenue DESC;

-- name: top_products
SELECT
    product,
    category,
    COUNT(*)                AS orders,
    SUM(quantity)           AS units_sold,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit), 2)   AS profit,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct
FROM sales
GROUP BY product, category
ORDER BY revenue DESC
LIMIT 10;

-- name: channel_performance
SELECT
    channel,
    COUNT(*)                AS orders,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct,
    ROUND(SUM(revenue) * 1.0 / COUNT(*), 2)      AS avg_order_value
FROM sales
GROUP BY channel
ORDER BY revenue DESC;

-- name: segment_performance
SELECT
    customer_segment,
    COUNT(*)                AS orders,
    COUNT(DISTINCT customer_id) AS customers,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct,
    ROUND(SUM(revenue) * 1.0 / COUNT(*), 2)      AS avg_order_value
FROM sales
GROUP BY customer_segment
ORDER BY revenue DESC;

-- name: seasonality
SELECT
    month_num,
    CASE month_num
        WHEN 1 THEN 'Jan' WHEN 2 THEN 'Feb' WHEN 3 THEN 'Mar'
        WHEN 4 THEN 'Apr' WHEN 5 THEN 'May' WHEN 6 THEN 'Jun'
        WHEN 7 THEN 'Jul' WHEN 8 THEN 'Aug' WHEN 9 THEN 'Sep'
        WHEN 10 THEN 'Oct' WHEN 11 THEN 'Nov' ELSE 'Dec'
    END AS month_name,
    COUNT(*) AS orders,
    ROUND(SUM(revenue) / 2.0, 2) AS avg_monthly_revenue,
    ROUND(SUM(profit) / 2.0, 2)  AS avg_monthly_profit
FROM sales
GROUP BY month_num
ORDER BY month_num;

-- name: year_over_year
SELECT
    order_year,
    COUNT(*)                AS orders,
    ROUND(SUM(revenue), 2)  AS revenue,
    ROUND(SUM(profit), 2)   AS profit,
    ROUND(SUM(profit) * 100.0 / SUM(revenue), 2) AS profit_margin_pct
FROM sales
GROUP BY order_year
ORDER BY order_year;
