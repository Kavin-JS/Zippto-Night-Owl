-- Zippto Night Owl (DuckDB). Run from the folder holding the CSVs:  duckdb < analysis.sql
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('orders.csv', header=true, types={'created_at':'VARCHAR'});

-- 1. Normalise: UTC ('...Z') to IST, city spellings, refund rows linked to their parent order
CREATE OR REPLACE TABLE norm AS
SELECT * EXCLUDE (city, created_at),
  regexp_replace(order_id,'-R$','') AS parent_id,
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
    THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL '330 minutes'
    ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts
FROM raw;

-- 2. Deduplicate (same id, status and values once time and city are normalised), then drop tests
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM norm
QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system) = 1;
CREATE OR REPLACE TABLE clean AS SELECT * FROM dedup WHERE NOT is_test;

-- 3. One row per delivered order; refunds take the PARENT order's time
CREATE OR REPLACE TABLE refunds AS
SELECT parent_id, -sum(gmv) AS refund FROM clean WHERE status='REFUNDED' GROUP BY 1;
CREATE OR REPLACE TABLE orders AS
SELECT c.*, coalesce(r.refund,0) AS refund,
  CASE WHEN hour(ts) < 4 THEN 'night' ELSE 'day' END AS band,
  ts >= TIMESTAMP '2026-09-28' AS since_launch
FROM clean c LEFT JOIN refunds r USING (parent_id) WHERE status='DELIVERED';

-- 4. Unit economics. Night store cost: every night-enabled store, every night, orders or not
CREATE OR REPLACE TABLE costs AS SELECT * FROM read_json_auto('cost_sheet.json');
CREATE OR REPLACE TABLE econ AS
SELECT o.*, k.gross_margin_on_goods*(gmv-discount)+delivery_fee AS net_rev,
  h.rider_cost_per_order AS rider, k.packaging_cost_per_order AS pack
FROM orders o CROSS JOIN costs k
JOIN read_csv('cost_rider_by_hour.csv') h ON h.hour = hour(o.ts)
WHERE since_launch;

CREATE OR REPLACE TABLE store_cost AS
SELECT s.city, count(*) * (SELECT datediff('day', DATE '2026-09-28', max(ts)::DATE)+1 FROM orders)
  * (SELECT night_store_cost_per_store_per_night_inr FROM costs) AS cost
FROM read_csv('stores.csv') s WHERE night_enabled GROUP BY 1;

CREATE OR REPLACE VIEW margin_city AS
SELECT city, band, count(*) AS orders, sum(net_rev-rider-pack) AS before_store,
  sum(refund) AS refunded,
  CASE WHEN band='night' THEN any_value(s.cost) ELSE 0 END AS store_cost
FROM econ LEFT JOIN store_cost s USING (city) GROUP BY city, band;

.print Q1 delivered orders
SELECT count(*) FROM orders;
.print Q2 net GMV by city since launch
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM econ GROUP BY 1 ORDER BY 2 DESC;
.print Q3 Q4 Q5 Q9 by band since launch
SELECT band, count(*) AS orders, round(100*count(*)/sum(count(*)) OVER (),2) AS share_pct,
  round(avg(gmv),2) AS aov,
  round(100*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct,
  round(100*sum(refund)/sum(gmv),2) AS refund_pct
FROM econ GROUP BY 1;
.print Q6 contribution margin per order (second column also deducts refunds)
SELECT band, round(sum(before_store-store_cost)/sum(orders),2) AS cm_per_order,
  round(sum(before_store-store_cost-refunded)/sum(orders),2) AS cm_after_refunds
FROM margin_city GROUP BY 1;
.print Q7 night margin per order by city
SELECT city, round((before_store-store_cost)/orders,2) AS cm FROM margin_city WHERE band='night' ORDER BY 2;
.print Q8 night repeat rate
SELECT count(*) AS night_customers, round(100*avg((n>=2)::INT),2) AS repeat_pct
FROM (SELECT customer_id, count(*) n FROM econ WHERE band='night' GROUP BY 1);
.print Q10 duplicate rows removed (by status)
SELECT status, count(*) FROM (SELECT status FROM norm EXCEPT ALL SELECT status FROM dedup) GROUP BY ROLLUP(status);
.print Q11 raw UTC rows
SELECT count(*) FROM raw WHERE created_at LIKE '%Z';
.print Q12 experiment
WITH u AS (SELECT a.customer_id, experiment_group AS g, count(e.order_id) AS n
  FROM read_csv('experiment_assignment.csv') a
  LEFT JOIN econ e ON e.customer_id=a.customer_id AND e.band='night' GROUP BY 1,2),
s AS (SELECT g, count(*) users, sum(n) orders, avg(n) per_user, var_samp(n) v FROM u GROUP BY g)
SELECT *, 100*(per_user/(SELECT per_user FROM s WHERE g='control')-1) AS lift_pct,
  sqrt(v/users) AS se FROM s;

.print CHECKS
SELECT count(*) AS conflicting_dups FROM (SELECT order_id,status FROM norm GROUP BY 1,2
  HAVING count(DISTINCT (ts,city,gmv,customer_id))>1);
SELECT count(*) AS unmapped_city FROM norm WHERE city IS NULL;
SELECT min(ts), max(ts) FROM orders;
SELECT count(*) AS refunds_without_delivered_parent FROM refunds WHERE parent_id NOT IN (SELECT parent_id FROM orders);
SELECT night_enabled, since_launch, count(*) AS night_orders FROM orders JOIN read_csv('stores.csv') USING(store_id)
  WHERE band='night' GROUP BY 1,2;
SELECT experiment_group, band, avg(delivery_fee) fee, avg(discount) disc, count(*) FROM econ JOIN read_csv('experiment_assignment.csv') USING(customer_id) GROUP BY 1,2 ORDER BY 1,2;
SELECT experiment_group, since_launch, band, count(*) FROM orders JOIN read_csv('experiment_assignment.csv') USING(customer_id) GROUP BY 1,2,3 ORDER BY 1,2,3;
