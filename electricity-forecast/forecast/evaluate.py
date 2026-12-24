"""Rolling-origin backtest and the statistics used to judge it."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import stats

from .data import TZ
from .models import fit_predict


def _month(job):
    x, y, start, end, quantiles = job
    # Stop two days early: later hours are not known when the month's first forecast is due.
    train = x.index < start - pd.Timedelta(days=2)
    test = (x.index >= start) & (x.index < end)
    return fit_predict(x[train], y[train], x[test], quantiles)


def backtest(x: pd.DataFrame, y: pd.Series, first: str, last: str, quantiles: bool = True, workers: int = 4) -> pd.DataFrame:
    """Refit at the start of every local month on everything before it, then forecast that month."""
    months = pd.date_range(first, pd.Timestamp(last) + pd.offsets.MonthBegin(1), freq="MS", tz=TZ).tz_convert("UTC")
    jobs = [(x, y, a, b, quantiles) for a, b in zip(months[:-1], months[1:])]
    with ProcessPoolExecutor(workers) as pool:
        return pd.concat(pool.map(_month, jobs))


def margin(actual: pd.Series, out: pd.DataFrame, nominal: float = 0.8) -> float:
    """How far to move both interval ends, as a share of the forecast, to cover `nominal` of past hours."""
    miss = (pd.concat([out["q10"] - actual, actual - out["q90"]], axis=1).max(axis=1, skipna=False) / out["boosted"]).dropna()
    return float(miss.quantile(nominal)) if len(miss) >= 500 else np.nan


def widen(out: pd.DataFrame, by: float | pd.Series) -> pd.DataFrame:
    """Move the interval ends out (or in, if `by` is negative), always keeping the forecast inside."""
    shift = out["boosted"] * by
    return out.assign(q10=np.minimum(out["q10"] - shift, out["boosted"]), q90=np.maximum(out["q90"] + shift, out["boosted"]))


def calibrate(out: pd.DataFrame, actual: pd.Series, months: int = 3) -> pd.DataFrame:
    """Reset the interval width each month from the misses of the previous few months, which were known by then."""
    local = out.index.tz_convert(TZ)
    start = pd.Series(pd.DatetimeIndex(local.tz_localize(None).to_period("M").start_time).tz_localize(TZ), out.index)
    by = pd.Series(np.nan, out.index)
    for month in start.unique():
        past = (out.index >= month - pd.DateOffset(months=months)) & (out.index < month - pd.Timedelta(days=2))
        by[start == month] = margin(actual.reindex(out.index)[past], out[past])
    return widen(out, by)


def score(actual: pd.Series, forecast: pd.Series) -> dict:
    error = (forecast - actual).dropna()
    actual = actual[error.index]
    days = error.index.tz_convert(TZ).date
    peak = actual.groupby(days).idxmax()
    top = forecast[error.index].groupby(days).max() / actual.groupby(days).max() - 1
    return {
        "hours": len(error),
        "mape": (error.abs() / actual).mean() * 100,
        "mae_mw": error.abs().mean(),
        "bias_mw": error.mean(),
        "peak_hour_mape": (error[peak].abs() / actual[peak]).mean() * 100,
        "daily_peak_mape": top.abs().mean() * 100,
    }


def diebold_mariano(actual: pd.Series, a: pd.Series, b: pd.Series, lags: int = 7) -> dict:
    """Is forecast a's absolute error different from b's?

    Losses are averaged by day first, since the 24 hours of one forecast are not
    independent, and the variance is Newey-West across days.
    """
    gap = ((a - actual).abs() - (b - actual).abs()).dropna()
    d = gap.groupby(gap.index.tz_convert(TZ).date).mean().to_numpy()
    e = d - d.mean()
    n = len(d)
    var = (e @ e) / n + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lags + 1))
    t = d.mean() / np.sqrt(var / n)
    return {"days": n, "mean_gap_mw": d.mean(), "t": t, "p": 2 * stats.norm.sf(abs(t))}


def coverage(actual: pd.Series, low: pd.Series, high: pd.Series) -> float:
    ok = actual.notna() & low.notna() & high.notna()
    return float(((actual >= low) & (actual <= high))[ok].mean())
