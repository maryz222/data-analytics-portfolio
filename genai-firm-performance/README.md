# Generative AI exposure and firm performance | Did ChatGPT change how exposed firms performed?

**Research question**  
After ChatGPT's release in November 2022, did U.S. firms whose workforces were more exposed to large language models see different profitability or revenue growth than less-exposed firms?

**Conclusion**  
There is no credible evidence of an effect in 2023–2024. A standard difference-in-differences regression says more-exposed firms grew more slowly after ChatGPT: one standard deviation more exposure goes with 3.2 percentage points slower revenue growth (p = 0.02). The event study shows why that is misleading. High-exposure firms' relative performance was already falling between 2020 and 2022, and their 2023 and 2024 coefficients are close to zero. The negative estimate comes from a pre-existing trend, not from ChatGPT.

![Two event-study charts. For both ROA and revenue growth, exposed firms did relatively better in 2019–2021 than in the 2022 base year, and the 2023 and 2024 coefficients sit near zero, with confidence intervals spanning zero except ROA in 2024.](event-study.png)

## Recommendations

For a leader or analyst using numbers like these to judge AI's effect:

1. **Do not cut or expand AI plans because of the headline estimate.** The 3.2-point estimate reflects a slowdown that began before ChatGPT, so it is not evidence of what AI did.
2. **Ask for the pre-trend before believing a before-and-after claim.** One chart of the years before the change was enough to overturn this result.
3. **Measure adoption, not exposure.** Exposure shows which jobs could use AI, not which firms did. A company can record who uses which tool and when.
4. **Stagger the rollout.** Giving teams access at different, ideally random, times creates the comparison group this study lacks.

## Findings

**The simple estimate points to harm.** I compare firms by their 2021 occupational mix, before ChatGPT existed. With firm and year fixed effects, exposure predicts slower revenue growth after 2022 (−1.32 per unit of exposure, p = 0.02) and lower ROA (−0.40, p = 0.07). Adding industry-by-year fixed effects leaves the estimates almost unchanged but less precise. Read at face value, these numbers would say AI-exposed firms lost ground.

**Pre-trends account for all of it.** The event study estimates a separate coefficient for each year relative to 2022. Exposed firms had relatively higher revenue growth in 2019 and 2020 (5.7 and 8.5 percentage points per standard deviation) and higher ROA in 2020 and 2021. Joint tests reject parallel pre-trends for both outcomes (F = 8.5 and 6.4, p < 0.001). After 2022 there is no further break: revenue-growth coefficients are 0.3 and 0.1 points, with confidence intervals spanning zero. The difference-in-differences coefficient is negative only because it compares a strong pre-period with 2022.

**The pattern survives every robustness check, including the pre-trend.** Estimates are similar for firms observed both before and after ChatGPT, and for firms with at least $10 million in assets. An alternative exposure measure based on GPT-4 task ratings ([Eloundou et al., 2023](https://arxiv.org/abs/2303.10130)) gives the same signs and even stronger pre-trends (F = 11.7 and 18.3). All estimates are in [did_estimates.csv](results/did_estimates.csv) and [event_study.csv](results/event_study.csv).

**I found and fixed a bug in my own data pipeline.** The first version of the Revelio query kept a job only if the worker had both a previous and a next job. That dropped 69% of positions active in January 2021, including most people still in their jobs. Before changing anything, I reproduced every coefficient, standard error and R² of the original Stata tables in Python. The corrected exposure index correlates 0.94 with the original, and fixing it made the estimates larger and more precise, as expected when measurement noise is removed. The conclusion did not change. [original_vs_corrected.csv](results/original_vs_corrected.csv) shows both versions side by side.

## Results

Coefficients per unit of exposure (one standard deviation is 0.024), with firm-clustered standard errors in parentheses:

| Specification | ROA | Revenue growth |
|---|---:|---:|
| Firm + year fixed effects | −0.40 (0.22) | **−1.32 (0.56)** |
| + log assets | **−0.58 (0.20)** | **−1.28 (0.57)** |
| Firm + industry-by-year fixed effects | −0.44 (0.31) | −1.34 (0.81) |
| Total assets ≥ $10M | **−0.31 (0.14)** | **−1.11 (0.55)** |
| Event study: joint pre-trend F | **8.5** | **6.4** |
| Event study: 2023 coefficient | −0.00 (0.28) | 0.14 (0.89) |
| Event study: 2024 coefficient | **0.75 (0.31)** | 0.04 (0.88) |
| Firms / firm-years | 4,285 / 25,046 | 4,003 / 20,479 |

Bold marks p < 0.05. The panel covers 4,558 U.S. firms from 2018 to 2024.

## Method

**Exposure.** For each firm, I measure its 2021 workforce by two-digit occupation from Revelio Labs job histories. I count positions held in January 2021 plus workers who joined during the year, using Revelio's sampling weights. Exposure is the employment-weighted average of an occupation-level ChatGPT usage rate from [Chatterji et al. (2025)](https://www.nber.org/papers/w34255): the share of each occupation group's ChatGPT messages that are work-related. Firms need at least 10 employees and exposure coverage of at least 70% of employment. Firms with military occupations are excluded.

**Outcomes.** ROA and year-over-year revenue growth come from Compustat annual fundamentals for fiscal years 2018–2024. Both are winsorized at the 1st and 99th percentiles.

**Design.** This is a shift-share difference-in-differences design. Exposure is fixed at its 2021 level, ChatGPT's release is a common shock, and the post period is fiscal 2023–2024. The event study interacts exposure with year indicators, using 2022 as the base year, which tests the parallel-trends assumption the design depends on.

**Limitations.**
- The Chatterji rates take only five distinct values, so all variation comes from firms' shares of five broad occupation groups.
- They measure how work-oriented ChatGPT use is among users, not how many workers use it.
- Two post-treatment years may be too few to show organizational change.
- Accounting outcomes may miss effects on quality or costs that have not yet reached profits.

## Reproduce

Revelio and Compustat are licensed datasets, so this folder contains code and aggregate results only. The firm-level data stays in the git-ignored `data/` folder.

1. Run the queries in [sql/](sql) in order in BigQuery: occupation inputs, Compustat outcomes, then the exposure index and panel.
2. Export the panel with [05_export_panel.sql](sql/05_export_panel.sql) to `data/panel.csv`.
3. Run the analysis:

```bash
pip install pandas numpy scipy pyfixest matplotlib
python analysis/analysis.py      # every regression -> results/results.json
python analysis/make_tables.py   # readable CSV tables
python analysis/figures.py       # paper figures and the chart above
```

| File | Contents |
|---|---|
| [paper.pdf](paper.pdf) | Full paper with tables, figures and discussion |
| [sql/03_exposure_and_panel.sql](sql/03_exposure_and_panel.sql) | Corrected exposure index and the merged firm-year panel |
| [analysis/analysis.py](analysis/analysis.py) | Fixed-effects regressions, event studies, robustness checks and descriptive statistics |
| [results/](results) | All estimates as CSV and JSON, including the original pipeline's results |
| [figures/](figures) | Paper Figures 1–6 |
