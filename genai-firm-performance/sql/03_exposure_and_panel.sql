-- Rebuild the exposure index with every Revelio position kept (the original
-- Phase 3 used INNER JOINs that dropped positions without both a previous and
-- a next position). Everything else follows the original pipeline:
--   2021 count per firm x SOC2 = January 2021 headcount + 2021 external inflows,
--   weighted by Revelio's sampling weight; same exposure filters and panel merge.
-- Writes new *_fixed tables only. Nothing existing is modified.

-- Step 1: 2021 occupation counts per firm, all positions kept.
CREATE OR REPLACE TABLE `Marys_tables.revelio_counts_2021_fixed` AS
WITH p AS (
  SELECT user_id, position_number, rcid, startdate, enddate, weight,
         SUBSTR(onet_code, 1, 2) AS soc2_code
  FROM `individual_positions.raw_positions`
  WHERE onet_code IS NOT NULL
),
prev AS (
  -- Company of each person's previous position, keyed to the following position number.
  SELECT user_id, position_number + 1 AS position_number,
         ARRAY_AGG(DISTINCT rcid IGNORE NULLS) AS prev_rcids
  FROM p
  GROUP BY 1, 2
),
us AS (
  SELECT rcid, CAST(gvkey AS STRING) AS gvkey
  FROM `company_ref.US_companies`
  WHERE gvkey IS NOT NULL
),
x AS (
  SELECT
    us.gvkey,
    p.soc2_code,
    p.weight,
    (p.startdate IS NULL OR SUBSTR(p.startdate, 1, 7) < '2021-02')
      AND (p.enddate IS NULL OR SUBSTR(p.enddate, 1, 7) >= '2021-01') AS active_jan,
    SUBSTR(p.startdate, 1, 7) BETWEEN '2021-01' AND '2021-12'
      AND (pr.prev_rcids IS NULL OR p.rcid NOT IN UNNEST(pr.prev_rcids)) AS external_inflow
  FROM p
  JOIN us USING (rcid)
  LEFT JOIN prev pr USING (user_id, position_number)
  WHERE REGEXP_CONTAINS(p.soc2_code, r'^\d{2}$')
)
SELECT
  gvkey,
  soc2_code,
  SUM(IF(active_jan, weight, 0)) + SUM(IF(external_inflow, weight, 0)) AS yearly_scaled_count
FROM x
GROUP BY gvkey, soc2_code
HAVING yearly_scaled_count > 0;

-- Step 2: firm-level exposure, same filters as Phase 4.
CREATE OR REPLACE TABLE `Marys_tables.firm_llm_measures_fixed` AS
WITH s AS (
  SELECT
    gvkey, soc2_code,
    yearly_scaled_count / SUM(yearly_scaled_count) OVER (PARTITION BY gvkey) AS occupation_share,
    SUM(yearly_scaled_count) OVER (PARTITION BY gvkey) AS firm_total_employees
  FROM `Marys_tables.revelio_counts_2021_fixed`
),
military_firms AS (
  SELECT DISTINCT gvkey FROM `Marys_tables.revelio_counts_2021_fixed` WHERE soc2_code = '55'
)
SELECT
  s.gvkey,
  SUM(s.occupation_share * d.work_usage_rate) AS chatterji_chatgpt_usage,
  SUM(s.occupation_share * d.asking_rate) AS chatterji_asking_usage,
  SUM(s.occupation_share * d.doing_rate) AS chatterji_doing_usage,
  SUM(s.occupation_share * e.llm_exposure_score) AS eloundou_exposure,
  MAX(s.firm_total_employees) AS total_employees_2021,
  COUNT(DISTINCT s.soc2_code) AS n_occupations,
  SUM(IF(d.work_usage_rate IS NOT NULL, s.occupation_share, 0)) AS chatterji_coverage,
  SUM(IF(e.llm_exposure_score IS NOT NULL, s.occupation_share, 0)) AS eloundou_coverage,
  SUM(IF(d.work_usage_rate >= 0.50, s.occupation_share, 0)) AS high_usage_share,
  SUM(IF(e.llm_exposure_score >= 0.70, s.occupation_share, 0)) AS high_exposure_share
FROM s
LEFT JOIN `Marys_tables.chatterji_chatgpt_usage` d USING (soc2_code)
LEFT JOIN `Marys_tables.eloundou_exposure_soc2` e USING (soc2_code)
WHERE s.gvkey NOT IN (SELECT gvkey FROM military_firms)
GROUP BY s.gvkey
HAVING chatterji_coverage >= 0.70
   AND eloundou_coverage >= 0.70
   AND total_employees_2021 >= 10;

-- Step 3: merge with Compustat, same as Phase 6.
CREATE OR REPLACE TABLE `Marys_tables.final_panel_fixed` AS
SELECT
  c.gvkey, c.fyear AS year, c.datadate, c.company_name, c.ticker, c.cusip,
  c.sic_code, c.industry_2digit,
  c.total_assets, c.revenue, c.net_income, c.ebitda,
  c.employees AS compustat_employees, c.capex, c.log_assets,
  c.roa_wins AS roa, c.revenue_growth_wins AS revenue_growth, c.post_chatgpt,
  m.chatterji_chatgpt_usage, m.chatterji_asking_usage, m.chatterji_doing_usage,
  m.eloundou_exposure,
  m.total_employees_2021 AS revelio_employees_2021, m.n_occupations,
  m.chatterji_coverage, m.eloundou_coverage, m.high_usage_share, m.high_exposure_share,
  m.chatterji_chatgpt_usage * c.post_chatgpt AS usage_x_post,
  m.eloundou_exposure * c.post_chatgpt AS exposure_x_post
FROM `Marys_tables.compustat_winsorized` c
JOIN `Marys_tables.firm_llm_measures_fixed` m ON c.gvkey = m.gvkey
WHERE c.fyear BETWEEN 2018 AND 2024;

-- Step 4: firms observed both before and after ChatGPT, same as Phase 6b.
CREATE OR REPLACE TABLE `Marys_tables.final_panel_balanced_fixed` AS
SELECT fp.*
FROM `Marys_tables.final_panel_fixed` fp
JOIN (
  SELECT gvkey
  FROM `Marys_tables.final_panel_fixed`
  GROUP BY gvkey
  HAVING MAX(IF(year <= 2022, 1, 0)) = 1 AND MAX(IF(year >= 2023, 1, 0)) = 1
) USING (gvkey);
