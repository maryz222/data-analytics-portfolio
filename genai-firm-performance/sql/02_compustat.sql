-- Compustat outcomes, fiscal years 2018-2024.
-- ROA = net income / total assets; revenue growth = year-over-year change in sales.
-- Both are winsorized at the 1st and 99th percentiles of all Compustat firms.
-- Revenue growth is missing in 2018 because the extract starts that year.

CREATE OR REPLACE TABLE `Marys_tables.compustat_clean` AS
WITH base AS (
  SELECT
    CAST(gvkey AS STRING) AS gvkey,
    CAST(fyear AS INT64) AS fyear,
    datadate,
    conm AS company_name,
    CAST(sich AS INT64) AS sic_code,
    CAST(`at` AS FLOAT64) AS total_assets,
    CAST(ni AS FLOAT64) AS net_income,
    CAST(sale AS FLOAT64) AS revenue,
    CAST(ebitda AS FLOAT64) AS ebitda,
    CAST(emp AS FLOAT64) AS employees,
    CAST(capx AS FLOAT64) AS capex,
    tic AS ticker,
    cusip
  FROM `Compustat.Yearly`
  WHERE fyear BETWEEN 2018 AND 2024
    AND conm IS NOT NULL
    AND CAST(`at` AS FLOAT64) > 0
    AND CAST(ni AS FLOAT64) IS NOT NULL
    AND CAST(sale AS FLOAT64) > 0
)
SELECT
  *,
  SAFE_DIVIDE(net_income, total_assets) AS roa,
  SAFE_DIVIDE(revenue - LAG(revenue) OVER (PARTITION BY gvkey ORDER BY fyear),
              LAG(revenue) OVER (PARTITION BY gvkey ORDER BY fyear)) AS revenue_growth,
  IF(fyear >= 2023, 1, 0) AS post_chatgpt,
  CAST(FLOOR(sic_code / 100) AS INT64) AS industry_2digit,
  LN(total_assets) AS log_assets
FROM base;

CREATE OR REPLACE TABLE `Marys_tables.compustat_winsorized` AS
WITH p AS (
  SELECT
    APPROX_QUANTILES(roa, 100)[OFFSET(1)] AS roa_p1,
    APPROX_QUANTILES(roa, 100)[OFFSET(99)] AS roa_p99,
    APPROX_QUANTILES(revenue_growth, 100)[OFFSET(1)] AS growth_p1,
    APPROX_QUANTILES(revenue_growth, 100)[OFFSET(99)] AS growth_p99
  FROM `Marys_tables.compustat_clean`
  WHERE roa IS NOT NULL AND revenue_growth IS NOT NULL
)
SELECT
  c.*,
  LEAST(GREATEST(c.roa, p.roa_p1), p.roa_p99) AS roa_wins,
  LEAST(GREATEST(c.revenue_growth, p.growth_p1), p.growth_p99) AS revenue_growth_wins
FROM `Marys_tables.compustat_clean` c
CROSS JOIN p;
