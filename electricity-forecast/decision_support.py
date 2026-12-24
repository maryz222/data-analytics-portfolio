"""What a planner could do with a second forecast. Run after run_backtest.py --final.

Both rules are set on the development period (2022-2023) and then applied to the test period.
Writes results/decision_support.csv, results/blend.csv and dashboard/data.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from forecast import data, evaluate, features

HERE = Path(__file__).parent
BIG_MISS = 4.0  # percent, average over the day
WEIGHTS = (0.0, 0.25, 0.35, 0.5, 1.0)  # share given to this model


def daily(p: pd.DataFrame) -> pd.DataFrame:
    day = p.index.tz_convert(data.TZ).date
    return pd.DataFrame({
        "ercot_mape": ((p["ercot_forecast"] - p["actual"]).abs() / p["actual"]).groupby(day).mean() * 100,
        "disagreement": ((p["boosted"] - p["ercot_forecast"]).abs() / p["ercot_forecast"]).groupby(day).mean() * 100,
    })


def main() -> None:
    parts = {p: pd.read_csv(HERE / "data" / f"predictions_{p}.csv", index_col=0, parse_dates=True)
             for p in ("development", "test")}
    days = {p: daily(f) for p, f in parts.items()}
    cuts = days["development"]["disagreement"].quantile([0.5, 0.9]).to_numpy()

    rows = []
    for period, d in days.items():
        d["level"] = pd.cut(d["disagreement"], [-1, *cuts, np.inf], labels=["low", "medium", "high"]).astype(str)
        for level, g in d.groupby("level"):
            rows.append({"period": period, "disagreement": level, "days": len(g), "ercot_mape": g["ercot_mape"].mean(),
                         "big_miss_days": int((g["ercot_mape"] > BIG_MISS).sum()),
                         "big_miss_share": (g["ercot_mape"] > BIG_MISS).mean()})
    table = pd.DataFrame(rows)
    table.to_csv(HERE / "results" / "decision_support.csv", index=False, float_format="%.4f")

    mix = lambda p, w: w * p["boosted"] + (1 - w) * p["ercot_forecast"]
    dev = parts["development"]
    best = min(WEIGHTS, key=lambda w: evaluate.score(dev["actual"], mix(dev, w))["mape"])
    blend = pd.DataFrame([
        {"period": period, "model_weight": best, "ercot_mape": evaluate.score(p["actual"], p["ercot_forecast"])["mape"],
         "blend_mape": evaluate.score(p["actual"], mix(p, best))["mape"],
         **evaluate.diebold_mariano(p["actual"], mix(p, best), p["ercot_forecast"])} for period, p in parts.items()])
    blend.to_csv(HERE / "results" / "blend.csv", index=False, float_format="%.4f")
    print(table.round(3).to_string(index=False), blend.round(4).to_string(index=False), sep="\n\n")

    # Hourly results for the dashboard, in units of 10 MW.
    both = pd.concat(parts.values())
    raw = data.load_demand("2019-01-01", "2026-11-30")
    x = features.build(features.clean(raw["demand"]), data.load_temperature("2019-01-01", "2026-11-30"), both.index)
    local, out = both.index.tz_convert(data.TZ), []
    tens = lambda s: (s / 10).round().astype(int).tolist()
    for day, g in both.groupby(local.date):
        f, period = x.loc[g.index[0]], "test" if day.year >= 2024 else "development"
        kinds = [name for name, hit in (("hot", f["temp_max"] >= 35), ("cold", f["temp_min"] <= 2),
                                        ("weekend", f["weekday"] >= 5), ("holiday", f["holiday"] == 1)) if hit]
        out.append({"d": str(day), "p": period[0], "k": kinds, "r": days[period].loc[day, "level"],
                    "g": round(float(days[period].loc[day, "disagreement"]), 1),
                    "h": g.index.tz_convert(data.TZ).hour.tolist(),
                    **{short: tens(g[c]) for short, c in (("a", "actual"), ("m", "boosted"), ("e", "ercot_forecast"),
                                                          ("w", "last_week"), ("lo", "q10"), ("hi", "q90"))}})
    payload = {"days": out, "risk": rows, "blend": blend.to_dict("records")}
    (HERE / "dashboard" / "data.json").write_text(json.dumps(payload, separators=(",", ":")))


if __name__ == "__main__":
    main()
