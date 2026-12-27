-- 02_questions.sql: the 12 business questions. Each block starts with "-- Q<n>:" and is run by src/build.py.

-- Q1: Delivered orders after cleaning, all 16 weeks
SELECT count(*) AS delivered_orders FROM orders_clean;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rnk, city,
       round(sum(gmv), 2) AS gmv, round(sum(refund_amount), 2) AS refunds,
       round(sum(gmv - refund_amount), 2) AS net_gmv
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;

-- Q3: Night share of orders since launch (%)
SELECT count(*) FILTER (band = 'night') AS night_orders, count(*) AS all_orders,
       round(100.0 * count(*) FILTER (band = 'night') / count(*), 2) AS night_share_pct
FROM orders_clean WHERE since_launch;

-- Q4: Average order value (GMV), night and day, since launch
SELECT band, count(*) AS orders, round(avg(gmv), 2) AS aov
FROM orders_clean WHERE since_launch GROUP BY band ORDER BY band DESC;

-- Q5: On-time % (delivered within promised minutes), night and day, since launch
SELECT band, any_value(promised_minutes) AS promised_minutes, round(avg(delivered_minutes), 2) AS avg_minutes,
       round(100.0 * avg(on_time::INT), 2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY band ORDER BY band DESC;

-- Q6: Contribution margin per order, night and day, since launch (all store-nights charged)
WITH o AS (
  SELECT band, count(*) AS orders, sum(net_revenue) AS net_revenue, sum(rider_cost) AS rider,
         sum(packaging_cost) AS packaging
  FROM orders_clean WHERE since_launch GROUP BY band),
s AS (SELECT 'night' AS band, sum(store_cost) AS store_cost FROM store_nights)
SELECT band, orders, round(net_revenue / orders, 2) AS net_revenue, round(rider / orders, 2) AS rider,
       round(packaging / orders, 2) AS packaging, round(coalesce(store_cost, 0) / orders, 2) AS night_store,
       round((net_revenue - rider - packaging - coalesce(store_cost, 0)) / orders, 2) AS cm_per_order
FROM o LEFT JOIN s USING (band) ORDER BY band DESC;

-- Q7: Contribution margin per night order by city, most negative first
WITH o AS (SELECT city, count(*) AS night_orders, sum(cm_before_store) AS cm FROM orders_clean
           WHERE since_launch AND band = 'night' GROUP BY city),
s AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY city)
SELECT city, night_orders, round(cm / night_orders, 2) AS cm_before_store,
       round(store_cost / night_orders, 2) AS night_store, round((cm - store_cost) / night_orders, 2) AS cm_per_night_order
FROM o JOIN s USING (city) ORDER BY cm_per_night_order;

-- Q8: Night repeat rate: customers with 2+ night orders / customers with 1+
WITH c AS (SELECT customer_id, count(*) AS n FROM orders_clean
           WHERE since_launch AND band = 'night' GROUP BY customer_id)
SELECT count(*) AS night_customers, count(*) FILTER (n >= 2) AS repeaters,
       round(100.0 * count(*) FILTER (n >= 2) / count(*), 2) AS night_repeat_pct FROM c;

-- Q9: Refund rate (refunded GMV as % of GMV), by the band of the ORIGINAL order, since launch
SELECT band, round(sum(gmv), 2) AS gmv, round(sum(refund_amount), 2) AS refunded,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
FROM orders_clean WHERE since_launch GROUP BY band ORDER BY band DESC;

-- Q10: Duplicate order rows removed
SELECT (SELECT count(*) FROM orders_std) - (SELECT count(*) FROM orders_dedup) AS duplicate_rows_removed;

-- Q11: Raw rows with timestamps stamped in UTC
SELECT count(*) AS utc_rows, round(100.0 * count(*) / (SELECT count(*) FROM raw_orders), 2) AS pct_of_raw
FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12: Night orders per ASSIGNED user since launch, by group, and % lift
WITH u AS (SELECT a.experiment_group AS grp, a.customer_id, count(o.order_id) AS n
           FROM assignment a LEFT JOIN orders_clean o
             ON o.customer_id = a.customer_id AND o.since_launch AND o.band = 'night' GROUP BY ALL),
g AS (SELECT count(*) FILTER (grp = 'free_delivery') AS free_users, count(*) FILTER (grp = 'control') AS control_users,
             avg(n) FILTER (grp = 'free_delivery') AS f, avg(n) FILTER (grp = 'control') AS c FROM u)
SELECT free_users, control_users, round(f, 4) AS free_per_user, round(c, 4) AS control_per_user,
       round(100 * (f / c - 1), 2) AS lift_pct FROM g;
