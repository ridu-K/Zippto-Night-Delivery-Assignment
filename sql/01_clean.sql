-- 01_clean.sql  (DuckDB). Raw CSVs -> one clean, IST, delivered-orders table.
-- Run through src/build.py, from the repo root.

CREATE OR REPLACE TABLE raw_orders AS
SELECT row_number() OVER () AS raw_row, *
FROM read_csv('data/raw/orders.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE stores      AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TABLE customers   AS SELECT * FROM read_csv('data/raw/customers.csv');
CREATE OR REPLACE TABLE assignment  AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost  AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE params AS
SELECT gross_margin_on_goods AS gm, packaging_cost_per_order AS packaging,
       night_store_cost_per_store_per_night_inr AS night_store_cost,
       TIMESTAMP '2026-09-28 00:00:00' AS launch_ts
FROM read_json_auto('data/raw/cost_sheet.json');

-- Step 1: one clock. legacy_pos stamps UTC ("...Z"); the app stamps IST. Add 5h30m to UTC rows.
-- Step 2: one spelling per city.
CREATE OR REPLACE TABLE orders_std AS
SELECT raw_row, order_id, customer_id, store_id, rider_id,
       CASE WHEN lower(trim(city)) IN ('blr','bangalore','bengaluru') THEN 'Bengaluru'
            WHEN lower(trim(city)) IN ('bombay','mumbai')             THEN 'Mumbai'
            WHEN lower(trim(city)) IN ('gurgaon','gurugram')          THEN 'Gurugram'
            WHEN lower(trim(city)) IN ('hyd','hyderabad')             THEN 'Hyderabad'
       END AS city,
       city AS city_raw, created_at AS created_at_raw, source_system,
       created_at LIKE '%Z' AS was_utc,
       CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP)
         + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist,
       status, CAST(gmv AS DOUBLE) gmv, CAST(discount AS DOUBLE) discount,
       CAST(delivery_fee AS DOUBLE) delivery_fee, nullif(promo_code,'') promo_code,
       CAST(promised_minutes AS DOUBLE) promised_minutes,
       CAST(delivered_minutes AS DOUBLE) delivered_minutes,
       lower(is_test) = 'true' AS is_test
FROM raw_orders;

-- Step 3: keep one row per order_id. Copies agree on every field once clock and city are standardised
-- (checked in src/build.py), so it does not matter which copy is kept.
CREATE OR REPLACE TABLE orders_dedup AS
SELECT * FROM orders_std
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY raw_row) = 1;

-- Step 4: refunds are separate negative rows ("<order_id>-R"), stamped 6 hours AFTER the order.
-- Link them back to the order, so a refund takes the hour band and period of the order it belongs to.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -gmv AS refund_amount, ts_ist AS refund_row_ts
FROM orders_dedup WHERE status = 'REFUNDED' AND NOT is_test;

-- Step 5: delivered, non-test orders only. One row per order.
CREATE OR REPLACE TABLE orders_clean AS
SELECT o.order_id, o.customer_id, o.store_id, o.rider_id, o.city, o.ts_ist,
       CAST(o.ts_ist AS DATE) AS order_date, hour(o.ts_ist) AS hr,
       CASE WHEN hour(o.ts_ist) < 4 THEN 'night' ELSE 'day' END AS band,
       o.ts_ist >= p.launch_ts AS since_launch,
       CAST(floor(date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) / 7) AS INT) + 1 AS week_no,
       o.gmv, o.discount, o.delivery_fee, o.promo_code, o.promised_minutes, o.delivered_minutes,
       o.delivered_minutes <= o.promised_minutes AS on_time,
       coalesce(r.refund_amount, 0) AS refund_amount,
       a.experiment_group,
       p.gm * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
       rc.rider_cost_per_order AS rider_cost, p.packaging AS packaging_cost,
       p.gm * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - p.packaging AS cm_before_store
FROM orders_dedup o CROSS JOIN params p
JOIN rider_cost rc ON rc.hour = hour(o.ts_ist)
LEFT JOIN refunds r USING (order_id)
LEFT JOIN assignment a USING (customer_id)
WHERE o.status = 'DELIVERED' AND NOT o.is_test;

-- Calendar of EVERY night-enabled store on EVERY night since launch, zero-order nights included.
CREATE OR REPLACE TABLE store_nights AS
WITH nights AS (
  SELECT CAST(d AS DATE) AS night_date
  FROM range(DATE '2026-09-28', (SELECT max(order_date) + 1 FROM orders_clean), INTERVAL 1 DAY) t(d))
SELECT s.store_id, s.city, n.night_date, p.night_store_cost AS store_cost, count(o.order_id) AS night_orders,
       CAST(floor(date_diff('day', DATE '2026-08-03', n.night_date) / 7) AS INT) + 1 AS week_no
FROM stores s CROSS JOIN nights n CROSS JOIN params p
LEFT JOIN orders_clean o ON o.store_id = s.store_id AND o.order_date = n.night_date AND o.band = 'night'
WHERE s.night_enabled
GROUP BY ALL;
