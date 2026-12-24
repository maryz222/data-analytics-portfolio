"""Can a public-data model beat ERCOT's own day-ahead demand forecast?

Usage:
    python run_backtest.py          # development period only (2022-2023)
    python run_backtest.py --final  # adds the held-out test period (2024 on)

Model choices are made on the development period. The test period is scored
only after they are frozen.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from forecast import data, evaluate, features

RESULTS = Path(__file__).parent / "results"
MODELS = ("ercot_forecast", "last_week", "linear", "boosted")
PERIODS = {"development": ("2022-01-01", "2023-12-01"), "test": ("2024-01-01", "2026-11-01")}
WARM_UP = pd.DateOffset(months=3)  # earlier forecasts used only to set the first interval widths
FIRST = "2019-01-01"
LAST = "2026-11-30"


def regimes(x: pd.DataFrame) -> dict[str, pd.Series]:
    return {
        "all hours": x["temp"].notna(),
        "hot days (max >= 35C)": x["temp_max"] >= 35,
        "cold days (min <= 2C)": x["temp_min"] <= 2,
        "mild days": (x["temp_max"] < 35) & (x["temp_min"] > 2),
        "weekends": x["weekday"] >= 5,
        "holidays": x["holiday"] == 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)

    raw = data.load_demand(FIRST, LAST)
    demand = features.clean(raw["demand"])
    operator = features.clean(raw["ercot_forecast"])
    hours = demand.index[demand.index >= pd.Timestamp("2019-02-01", tz="UTC")]
    inputs = {
        "archived forecast": data.load_temperature(FIRST, LAST),
        "actual weather (leaky)": data.load_actual_temperature(FIRST, LAST),
    }
    x = {name: features.build(demand, temp, hours) for name, temp in inputs.items()}

    scores, tests, leaks, by_regime = [], [], [], []
    for period, (first, last) in PERIODS.items():
        if period == "test" and not args.final:
            continue
        early = str((pd.Timestamp(first) - WARM_UP).date())
        honest, leaky = (
            evaluate.backtest(f, features.relative(demand, f), early if name == "archived forecast" else first, last,
                              quantiles=name == "archived forecast")
            for name, f in x.items()
        )
        raw_ends = honest[["q10", "q90"]]
        honest = evaluate.calibrate(honest, demand)
        honest = honest[honest.index >= pd.Timestamp(first, tz=data.TZ)]
        honest["ercot_forecast"] = operator.reindex(honest.index)
        leaky["ercot_forecast"] = honest["ercot_forecast"]
        actual = demand.reindex(honest.index)
        # Every model is scored on exactly the same hours.
        same = honest[[*MODELS, "q10", "q90"]].notna().all(axis=1) & leaky["boosted"].notna() & actual.notna()
        honest, leaky, actual = honest[same], leaky[same], actual[same]

        for model in MODELS:
            scores.append({"period": period, "model": model, **evaluate.score(actual, honest[model])})
        for model in ("last_week", "linear", "boosted"):
            tests.append({"period": period, "model": model, "against": "ercot_forecast",
                          **evaluate.diebold_mariano(actual, honest[model], honest["ercot_forecast"])})
        for name, frame in (("archived forecast", honest), ("actual weather (leaky)", leaky)):
            leaks.append({"period": period, "weather": name, **evaluate.score(actual, frame["boosted"])})
        for name, mask in regimes(x["archived forecast"].reindex(honest.index)).items():
            for model in MODELS:
                by_regime.append({"period": period, "regime": name, "model": model,
                                  **evaluate.score(actual[mask], honest[model][mask])})
        inside = evaluate.coverage(actual, honest["q10"], honest["q90"])
        before = evaluate.coverage(actual, raw_ends["q10"].reindex(actual.index), raw_ends["q90"].reindex(actual.index))
        width = ((honest["q90"] - honest["q10"]) / actual).mean() * 100
        print(f"{period}: 80% interval covers {inside:.1%} ({before:.1%} before calibration), average width {width:.1f}% of demand")
        pd.DataFrame([{"period": period, "nominal": 0.8, "coverage": inside, "coverage_uncalibrated": before, "width_pct": width}]).to_csv(
            RESULTS / f"interval_{period}.csv", index=False, float_format="%.4f")
        honest.assign(actual=actual).round(1).to_csv(RESULTS.parent / "data" / f"predictions_{period}.csv")

    for name, rows in (("scores", scores), ("significance", tests), ("weather_leak", leaks), ("regimes", by_regime)):
        table = pd.DataFrame(rows)
        table.to_csv(RESULTS / f"{name}.csv", index=False, float_format="%.4f")
        print(f"\n{name}\n{table.round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
