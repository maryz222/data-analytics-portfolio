"""Features known at 10 a.m. Central on the day before delivery, and nothing later.

Demand is predicted relative to its level over the latest known week, because
ERCOT load grows every year and trees cannot extrapolate a trend.
"""

from __future__ import annotations

import holidays
import numpy as np
import pandas as pd

from .data import CITIES, TZ

ISSUE_HOUR = 10  # local time, day before delivery
PUBLICATION_LAG = 2  # newest usable hour starts this many hours before issue
# Winter Storm Uri: rolling blackouts, so metered load was not demand.
BLACKOUT = (pd.Timestamp("2021-02-14", tz="UTC"), pd.Timestamp("2021-02-21", tz="UTC"))


def cutoff(target: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Start of the newest demand hour that may be used for each target hour."""
    day = target.tz_convert(TZ).tz_localize(None).normalize() - pd.Timedelta(days=1)
    issue = (day + pd.Timedelta(hours=ISSUE_HOUR)).tz_localize(TZ)
    return issue.tz_convert("UTC") - pd.Timedelta(hours=PUBLICATION_LAG)


def build(demand: pd.Series, temperature: pd.DataFrame, target: pd.DatetimeIndex) -> pd.DataFrame:
    """One row of features per target hour. Indexes are hourly UTC."""
    known = cutoff(target)
    at = lambda series, when: series.reindex(when).to_numpy()
    back = lambda hours: target - pd.Timedelta(hours=hours)

    weights = pd.Series({c: v[2] for c, v in CITIES.items()})
    temp = temperature[list(weights.index)] @ (weights / weights.sum())
    local = target.tz_convert(TZ)
    x = pd.DataFrame(index=target)

    level = demand.rolling(168, min_periods=120).mean()
    x["level"] = at(level, known)
    for hours in (48, 72, 168, 336):  # 48 h back is always before the cutoff
        x[f"lag_{hours}"] = at(demand, back(hours)) / x["level"]
    x["last_day"] = at(demand.rolling(24, min_periods=18).mean(), known) / x["level"]
    # This morning against the same hours a week ago picks up a changing regime.
    morning = demand.rolling(6, min_periods=4).mean()
    x["morning"] = at(morning, known) / at(morning, known - pd.Timedelta(hours=168))

    x["temp"] = at(temp, target)
    for hours in (24, 72):  # buildings stay hot or cold for days
        x[f"temp_mean_{hours}"] = at(temp.rolling(hours, min_periods=hours // 2).mean(), target)
    for hours in (48, 168):
        x[f"temp_change_{hours}"] = x["temp"] - at(temp, back(hours))
    x["temp_week"] = at(temp.rolling(168, min_periods=120).mean(), known)
    by_day = temp.groupby(temp.index.tz_convert(TZ).date)
    dates = pd.Index(local.date)
    x["temp_max"] = by_day.max().reindex(dates).to_numpy()
    x["temp_min"] = by_day.min().reindex(dates).to_numpy()
    for city in ("dallas", "houston"):
        x[f"temp_{city}"] = at(temperature[city], target)
    every = temperature.reindex(target)
    x["temp_spread"] = every.max(axis=1) - every.min(axis=1)

    # The same clock hour on the newest day that has it: yesterday for the early
    # morning, two days back for the rest. Then how much weather has moved since.
    newest = target - pd.to_timedelta(np.where(back(24) <= known, 24, 48), unit="h")
    x["last_same_hour"] = at(demand, newest) / x["level"]
    x["temp_vs_same_hour"] = x["temp"] - at(temp, newest)
    x["day_vs_last_day"] = x["temp_mean_24"] - at(temp.rolling(24, min_periods=18).mean(), known)
    x["day_vs_week"] = x["temp_mean_24"] - x["temp_week"]
    for name, degrees in (("cooling", (temp - 18).clip(lower=0)), ("heating", (15 - temp).clip(lower=0))):
        x[f"{name}_vs_same_hour"] = at(degrees, target) - at(degrees, newest)
        x[f"{name}_vs_week"] = (at(degrees.rolling(24, min_periods=18).mean(), target)
                                - at(degrees.rolling(168, min_periods=120).mean(), known))

    years = range(local.year.min() - 1, local.year.max() + 2)
    calendar = holidays.US(subdiv="TX", years=years, categories=("public",))
    days_off = {d for d, name in calendar.items()
                if any(k in name for k in ("New Year", "Memorial", "Independence", "Labor", "Thanksgiving", "Christmas"))}
    off = pd.Series([d in days_off for d in dates], index=target)
    x["hour"] = local.hour
    x["weekday"] = local.day_of_week
    x["day_of_year"] = local.day_of_year
    x["holiday"] = off.astype(int).to_numpy()
    x["near_holiday"] = [int(any((d + pd.Timedelta(days=k)) in days_off for k in (-1, 1))) for d in dates]
    return x


def clean(demand: pd.Series) -> pd.Series:
    """Blank out values ERCOT load cannot take (its range is roughly 25 to 90 GW), and the 2021 blackouts."""
    blackout = (demand.index >= BLACKOUT[0]) & (demand.index < BLACKOUT[1])
    return demand.where(demand.between(15_000, 120_000) & ~blackout)


def relative(demand: pd.Series, x: pd.DataFrame) -> pd.Series:
    return np.log(demand.reindex(x.index) / x["level"])
