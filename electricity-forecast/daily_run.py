"""Issue tomorrow's forecast and score past ones. Meant to run once a day.

Forecasts are append-only: a day that has already been issued is never revised,
so live/forecasts.csv is a true out-of-sample record.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from forecast import data, evaluate, features, models

LIVE = Path(__file__).parent / "live"
COLUMNS = ["boosted", "q10", "q90", "last_week"]


def run(now: pd.Timestamp, live: Path = LIVE) -> None:
    live.mkdir(exist_ok=True)
    log = live / "forecasts.csv"
    today = now.tz_convert(data.TZ).tz_localize(None).normalize()
    tomorrow = today + pd.Timedelta(days=1)
    raw = data.load_demand("2019-01-01", str(today.date()))
    demand = features.clean(raw["demand"])

    issued = pd.read_csv(log, parse_dates=["hour_utc"]) if log.exists() else None
    if issued is None or str(tomorrow.date()) not in set(issued["delivery_day"]):
        target = pd.date_range(tomorrow, tomorrow + pd.Timedelta(days=1), freq="h", tz=data.TZ,
                               inclusive="left").tz_convert("UTC")
        last = str(target[-1].date())
        temperature = data.load_temperature("2019-01-01", last)
        # Extend the demand index so tomorrow's hours can look back at known ones.
        x = features.build(demand, temperature, target)
        if x.isna().any().any():
            raise RuntimeError(f"missing inputs: {x.columns[x.isna().any()].tolist()}")
        history = demand.index[(demand.index >= pd.Timestamp("2019-02-01", tz="UTC"))
                               & (demand.index < target[0] - pd.Timedelta(days=2))]
        past = features.build(demand, temperature, history)
        y = features.relative(demand, past)
        # Set the interval width from a fit that has not seen the last 90 days.
        recent = past.index >= past.index[-1] - pd.Timedelta(days=90)
        trial = models.fit_predict(past[~recent], y[~recent], past[recent])
        by = evaluate.margin(demand.reindex(trial.index), trial)
        out = evaluate.widen(models.fit_predict(past, y, x), by)[COLUMNS].round(0)
        out.insert(0, "delivery_day", str(tomorrow.date()))
        out.insert(1, "issued_at_utc", now.tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ"))
        out.rename_axis("hour_utc").to_csv(log, mode="a", header=not log.exists())
        issued = pd.read_csv(log, parse_dates=["hour_utc"])

    scored = issued.set_index("hour_utc").join(raw).dropna(subset=["demand", "ercot_forecast"])
    whole = scored.groupby("delivery_day")["demand"].transform("size") >= 23
    rows = [
        {"delivery_day": day, "model_mape": evaluate.score(g["demand"], g["boosted"])["mape"],
         "ercot_mape": evaluate.score(g["demand"], g["ercot_forecast"])["mape"],
         "inside_80_interval": evaluate.coverage(g["demand"], g["q10"], g["q90"])}
        for day, g in scored[whole].groupby("delivery_day")
    ]
    pd.DataFrame(rows, columns=["delivery_day", "model_mape", "ercot_mape", "inside_80_interval"]).to_csv(
        live / "scoreboard.csv", index=False, float_format="%.3f")


if __name__ == "__main__":
    run(pd.Timestamp.now("UTC"))
