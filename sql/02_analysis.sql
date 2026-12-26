CREATE VIEW coverage AS
SELECT destination_code, COUNT(*) AS amount_rows,
       COUNT(*) - COUNT(review_reason) AS clean_rows, COUNT(review_reason) AS review_rows
FROM quotes GROUP BY destination_code;

-- Equal weight per quote. Changes in provider mix can change these averages.
CREATE VIEW quarterly_summary AS
SELECT destination_code, quarter, amount_band, lcu_amount,
       COUNT(*) AS observations, COUNT(DISTINCT firm) AS providers,
       ROUND(AVG(total_cost_pct),5) AS mean_cost_pct,
       ROUND(AVG(100.0*lcu_fee/lcu_amount),5) AS mean_fee_pct,
       ROUND(AVG(fx_margin),5) AS mean_fx_margin_pct
FROM clean_quotes GROUP BY destination_code, quarter, amount_band, lcu_amount;

-- Require recorded matching attributes. Count each eligible group once.
CREATE VIEW fee_comparisons AS
WITH candidates AS (
    SELECT *, LOWER(TRIM(firm)) AS provider,
           MIN(lcu_fee) OVER (
             PARTITION BY destination_code, quarter, amount_band, lcu_amount,
                          payment_instrument, access_point, pickup_method, speed_actual
           ) AS min_fee
    FROM clean_quotes
    WHERE payment_instrument IS NOT NULL AND access_point IS NOT NULL
      AND pickup_method IS NOT NULL AND speed_actual IS NOT NULL
), grouped AS (
    SELECT destination_code, quarter, amount_band, lcu_amount, payment_instrument,
           access_point, pickup_method, speed_actual, COUNT(*) AS quotes_in_group,
           COUNT(DISTINCT provider) AS providers, MIN(lcu_fee) AS lowest_fee_rm,
           MIN(CASE WHEN lcu_fee=min_fee THEN total_cost_rm END) AS best_fee_first_rm,
           MIN(total_cost_rm) AS best_total_rm
    FROM candidates
    GROUP BY destination_code, quarter, amount_band, lcu_amount,
             payment_instrument, access_point, pickup_method, speed_actual
    HAVING COUNT(DISTINCT provider) >= 2
)
SELECT *, ROUND(best_fee_first_rm-best_total_rm,2) AS gap_rm
FROM grouped;

CREATE VIEW fee_summary AS
SELECT c.destination_code, c.clean_rows,
       COALESCE(SUM(f.quotes_in_group),0) AS matched_rows,
       COUNT(f.quarter) AS eligible_groups,
       SUM(CASE WHEN f.gap_rm>0 THEN 1 ELSE 0 END) AS reversals,
       ROUND(100.0 * SUM(CASE WHEN f.gap_rm>0 THEN 1 ELSE 0 END)
             / NULLIF(COUNT(f.quarter),0),2) AS reversal_pct
FROM coverage c LEFT JOIN fee_comparisons f USING(destination_code)
GROUP BY c.destination_code,c.clean_rows;

-- Hold the observed provider and service mix fixed across the two quarters.
CREATE VIEW matched_2022 AS
WITH services AS (
    SELECT destination_code, amount_band, lcu_amount, quarter,
           LOWER(TRIM(firm)) AS provider, payment_instrument, access_point,
           pickup_method, speed_actual, AVG(total_cost_pct) AS cost,
           AVG(fx_margin) AS fx, AVG(100.0*lcu_fee/lcu_amount) AS fee
    FROM clean_quotes
    WHERE quarter IN ('2022-Q2','2022-Q3')
      AND payment_instrument IS NOT NULL AND access_point IS NOT NULL
      AND pickup_method IS NOT NULL AND speed_actual IS NOT NULL
    GROUP BY 1,2,3,4,5,6,7,8,9
)
SELECT a.destination_code, a.amount_band, a.lcu_amount, a.provider,
       a.payment_instrument, a.access_point, a.pickup_method, a.speed_actual,
       a.cost AS q2_cost_pct, b.cost AS q3_cost_pct,
       ROUND(b.cost-a.cost,5) AS cost_change_pp,
       ROUND(b.fx-a.fx,5) AS fx_change_pp,
       ROUND(b.fee-a.fee,5) AS fee_change_pp
FROM services a JOIN services b USING(destination_code,amount_band,lcu_amount,
    provider,payment_instrument,access_point,pickup_method,speed_actual)
WHERE a.quarter='2022-Q2' AND b.quarter='2022-Q3';

CREATE VIEW change_summary AS
SELECT destination_code, amount_band, lcu_amount, COUNT(*) AS service_pairs,
       COUNT(DISTINCT provider) AS providers,
       ROUND(AVG(cost_change_pp),3) AS avg_cost_change_pp,
       ROUND(AVG(fx_change_pp),3) AS avg_fx_change_pp,
       ROUND(AVG(fee_change_pp),3) AS avg_fee_change_pp
FROM matched_2022 GROUP BY 1,2,3;
