-- Occupation-level exposure inputs, one row per two-digit SOC group.

-- Chatterji et al. (2025, NBER WP 34255), Figure 23: share of ChatGPT messages
-- that are work-related, by occupation group of the user. The paper reports
-- broad groups, so SOC 21-29 share one rate and SOC 31-55 share another.
-- Values are read from the published figure.
CREATE OR REPLACE TABLE `Marys_tables.chatterji_chatgpt_usage` AS
SELECT * FROM UNNEST([
  STRUCT('11' AS soc2_code, 'Management' AS occupation_name, 0.50 AS work_usage_rate, 0.30 AS asking_rate, 0.61 AS doing_rate),
  STRUCT('13', 'Business', 0.50, 0.30, 0.58),
  STRUCT('15', 'Computer/Math', 0.57, 0.47, 0.53),
  STRUCT('17', 'Engineering', 0.48, 0.38, 0.60),
  STRUCT('19', 'Science', 0.48, 0.31, 0.53),
  STRUCT('21', 'Community/Social Service', 0.44, 0.32, 0.44),
  STRUCT('23', 'Legal', 0.44, 0.32, 0.44),
  STRUCT('25', 'Education', 0.44, 0.32, 0.44),
  STRUCT('27', 'Arts/Design/Media', 0.44, 0.32, 0.44),
  STRUCT('29', 'Healthcare Practitioners', 0.44, 0.32, 0.44),
  STRUCT('31', 'Healthcare Support', 0.40, 0.32, 0.44),
  STRUCT('33', 'Protective Service', 0.40, 0.32, 0.44),
  STRUCT('35', 'Food Preparation', 0.40, 0.32, 0.44),
  STRUCT('37', 'Building/Grounds Cleaning', 0.40, 0.32, 0.44),
  STRUCT('39', 'Personal Care', 0.40, 0.32, 0.44),
  STRUCT('41', 'Sales', 0.40, 0.32, 0.44),
  STRUCT('43', 'Office/Administrative', 0.40, 0.32, 0.44),
  STRUCT('45', 'Farming/Fishing/Forestry', 0.40, 0.32, 0.44),
  STRUCT('47', 'Construction', 0.40, 0.32, 0.44),
  STRUCT('49', 'Installation/Maintenance', 0.40, 0.32, 0.44),
  STRUCT('51', 'Production', 0.40, 0.32, 0.44),
  STRUCT('53', 'Transportation', 0.40, 0.32, 0.44),
  STRUCT('55', 'Military', 0.40, 0.32, 0.44)
]);

-- Eloundou et al. (2023): GPT-4 task ratings. A task counts as exposed if rated
-- E1 or E2; the score is the unweighted share of exposed O*NET tasks per SOC group.
CREATE OR REPLACE TABLE `Marys_tables.eloundou_exposure_soc2` AS
SELECT
  SUBSTR(`Onet Code`, 1, 2) AS soc2_code,
  AVG(CASE UPPER(TRIM(gpt4_exposure)) WHEN 'E0' THEN 0.0 WHEN 'E1' THEN 1.0 WHEN 'E2' THEN 1.0 END) AS llm_exposure_score,
  COUNTIF(UPPER(TRIM(gpt4_exposure)) IN ('E0', 'E1', 'E2')) AS n_tasks
FROM `Marys_tables.LLM Exposure Scores`
WHERE REGEXP_CONTAINS(SUBSTR(`Onet Code`, 1, 2), r'^\d{2}$')
GROUP BY soc2_code
HAVING n_tasks >= 5;
