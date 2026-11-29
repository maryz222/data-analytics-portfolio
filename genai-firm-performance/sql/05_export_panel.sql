-- Export the regression panel for analysis/analysis.py. Save the result as
-- data/panel.csv (data/ is git-ignored: Compustat and Revelio are licensed).
SELECT gvkey, year, industry_2digit, log_assets, total_assets, roa, revenue_growth,
       post_chatgpt, chatterji_chatgpt_usage, eloundou_exposure
FROM `Marys_tables.final_panel_fixed`
ORDER BY gvkey, year;
