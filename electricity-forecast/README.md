# Texas electricity demand | Can a public-data model match the grid operator?

**Research question**  
ERCOT, which runs the Texas grid, publishes its own hourly demand forecast for the next day. How close can a model get using only free public data, and only what was known at 10 a.m. the day before?

**Conclusion**  
Close, but not level. On 1,033 held-out days (January 27, 2024 to November 30, 2026), the model's average hourly error was 2.8%, against 2.1% for ERCOT and 8.1% for repeating the same hour last week. ERCOT's lead of about 400 MW per hour is statistically clear (t = 11.6). The model's 80% intervals held up: they contained actual demand 79.9% of the time.

![Two charts. Top: average hourly error by month from 2022 to 2026. ERCOT's forecast is below the model in most months, both in the shaded development period and in the held-out test. Bottom: hourly demand for July 19 to 25, 2026. The model and ERCOT both follow the daily cycle closely, but the model falls about 4.5 GW short of the 91 GW peak on July 22.](electricity-forecast.png)

**[Open the interactive dashboard](https://maryz222.github.io/data-analytics-portfolio/electricity-forecast/dashboard/)** for the latest forecast, results by period and type of day, and any single day.

## Recommendations

For a planner or energy buyer who relies on ERCOT's forecast today:

1. **Plan on a blend, not on ERCOT alone.** Weighting ERCOT 65% and this model 35% lowered the held-out error from 2.08% to 1.97% (p < 0.001). The gain is small, about 58 MW per hour, but cheap to get.
2. **Add backup when the two forecasts disagree.** On the 46 test days with the widest gap, ERCOT missed by more than 4% on 28% of them. When the two agreed closely, it was 5% of 720 days.
3. **Keep a larger margin on near-freezing days.** ERCOT's error was 4.6% on days at 2°C or below, against 2.1% overall. This rests on 17 days.
4. **Judge any forecast on forecast weather.** Before buying a forecasting product, ask whether its accuracy was measured with actual weather. Here that shortcut would have hidden 78% of the gap to ERCOT.

The blend weight and the disagreement cutoffs were set on 2022–2023. I added this analysis after the main test was scored, and it assumes both forecasts are in hand when plans are made. Details are in [decision_support.csv](results/decision_support.csv) and [blend.csv](results/blend.csv).

## Findings

| Held-out test | Hourly error (MAPE) | Error at the peak hour | Average miss | Bias |
|---|---:|---:|---:|---:|
| Same hour last week | 8.10% | 9.10% | 4,465 MW | −13 MW |
| Linear model | 4.37% | 4.48% | 2,417 MW | +437 MW |
| **Gradient boosting (this model)** | **2.78%** | **3.04%** | **1,561 MW** | **+135 MW** |
| ERCOT's own forecast | 2.08% | 2.11% | 1,158 MW | +329 MW |

**Using actual weather would have hidden most of the gap.** Backtests often feed in the weather that happened instead of the weather that was forecast. I measured what that is worth. In the test period it cuts the same model's error from 2.78% to 2.24%, closing 78% of the gap to ERCOT. In the 2022–2023 development period it would have produced a false win: 2.51% against ERCOT's 2.69%, when the honest figure was 3.21%.

**A forecast labeled "one day ahead" can still leak.** The weather archive's one-day-ahead temperature for 9 p.m. was issued around 9 p.m. the evening before, 11 hours after this forecast is due. The model uses only weather forecasts at least two days old. That is stricter than necessary for some hours, and it handicaps the model.

**Extreme cold is hard for everyone.** On the 17 scored test days with a low of 2°C or below, the model's error was 5.0% and ERCOT's 4.6%. On hot days (35°C or more), ERCOT's lead was wider: 1.7% against 2.4%.

**The intervals needed correcting.** Quantile models trained on the past were too confident, covering 71% of test hours instead of 80%. Resetting the width each month from the previous three months' misses brought coverage to 79.9%, with an average width of 9% of demand.

## Method

**Data.** Hourly ERCOT demand and ERCOT's day-ahead forecast from the [U.S. Energy Information Administration](https://www.eia.gov/opendata/), 2019–2026. Archived GFS temperature forecasts for six Texas metro areas from [Open-Meteo](https://open-meteo.com/), weighted by population. The weather archive starts in March 2021, so earlier training years use observed temperatures. Those years are never scored.

**Model.** LightGBM predicts each hour's demand relative to the latest known week, so growth in Texas demand does not break it. Inputs are recent demand, temperature and how it has changed since the last known days, and the calendar. It is refit every month on earlier data only.

**Safeguards.**
- *No lookahead.* The newest demand used is the 8 a.m. hour on the day before. A unit test scrambles all later demand and confirms that no input changes, including across both clock changes.
- *A real holdout.* Design choices used 2022–2023 only, where I compared 11 variants. The two that mattered were adding 2019–2021 to the training data and describing how weather had changed; together they cut development error from 4.0% to 3.2%. The test period was then scored once.
- *Same hours for everyone.* Every model is scored on identical hours.
- *Significance.* Diebold-Mariano test on daily average errors with Newey-West standard errors, since the 24 hours of one forecast are not independent.

**Limitations.**
- The weather archive has a gap from December 30, 2023 to January 20, 2024, so January 1–26, 2024 is not scored. That includes a severe cold spell.
- I could not confirm what time each ERCOT forecast was issued. If it was after 10 a.m., ERCOT had fresher information than this model.
- EIA can revise demand after the fact, so the history may be slightly cleaner than what was available live.
- Only temperature is used. Humidity, wind and cloud forecasts are not archived far enough back.
- The February 2021 blackouts are removed from training, because metered load was not demand.

## Live record

[daily_run.py](daily_run.py) forecasts the next day and scores earlier forecasts once demand is published. Issued forecasts are never revised. [A scheduled workflow](../.github/workflows/electricity-forecast.yml) runs it every day and commits the record to `live/`.

## Reproduce

Get a free [EIA key](https://www.eia.gov/opendata/) and put `EIA_API_KEY=...` in a file named `.env` in this folder.

```bash
pip install -r requirements.txt
python run_backtest.py --final         # downloads the data, writes results/ (about 7 minutes)
python plot.py                         # draws the chart
python decision_support.py             # tests the recommendations and builds the dashboard data
python -m unittest discover tests      # 11 checks, including the lookahead test
```

| File | Contents |
|---|---|
| [forecast/data.py](forecast/data.py) | Downloads demand, ERCOT's forecast and archived weather |
| [forecast/features.py](forecast/features.py) | Model inputs and the 10 a.m. information cutoff |
| [forecast/models.py](forecast/models.py) | Last-week, linear, boosted and quantile models |
| [forecast/evaluate.py](forecast/evaluate.py) | Rolling backtest, interval calibration, significance test |
| [decision_support.py](decision_support.py) | Blend and disagreement tests, dashboard data |
| [dashboard/](dashboard) | The interactive dashboard, one page with no libraries |
| [results/](results) | Accuracy, significance, weather comparison and results by type of day |
