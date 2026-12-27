-- One row per ASSIGNED user, including users who never ordered (intention to treat).
CREATE OR REPLACE TABLE exp_users AS
SELECT a.customer_id, a.experiment_group AS grp, c.city, c.signup_date,
  count(o.order_id) FILTER (NOT o.since_launch)                         AS pre_orders,
  coalesce(sum(o.gmv) FILTER (NOT o.since_launch), 0)                   AS pre_gmv,
  count(o.order_id) FILTER (o.band='night')                             AS night_orders,
  coalesce(sum(o.gmv) FILTER (o.band='night'), 0)                       AS night_gmv,
  coalesce(sum(o.cm_before_store) FILTER (o.band='night'), 0)           AS night_cm,
  count(o.order_id) FILTER (o.band='day' AND o.since_launch)            AS day_orders,
  coalesce(sum(o.cm_before_store) FILTER (o.since_launch), 0)           AS total_cm,
  count(o.order_id) FILTER (o.band='night' AND week_no=9)  AS w1, count(o.order_id) FILTER (o.band='night' AND week_no=10) AS w2,
  count(o.order_id) FILTER (o.band='night' AND week_no=11) AS w3, count(o.order_id) FILTER (o.band='night' AND week_no=12) AS w4,
  count(o.order_id) FILTER (o.band='night' AND week_no=13) AS w5, count(o.order_id) FILTER (o.band='night' AND week_no=14) AS w6,
  count(o.order_id) FILTER (o.band='night' AND week_no=15) AS w7, count(o.order_id) FILTER (o.band='night' AND week_no=16) AS w8
FROM assignment a JOIN customers c USING (customer_id) LEFT JOIN orders_clean o USING (customer_id)
GROUP BY ALL;
