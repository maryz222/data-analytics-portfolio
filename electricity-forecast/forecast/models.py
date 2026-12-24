"""Forecasting models, simplest first. Each maps (train x, train y, test x) to log(demand / level)."""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

LGB = dict(n_estimators=600, learning_rate=0.03, num_leaves=31, min_child_samples=60, subsample=0.8,
           subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, random_state=0, verbose=-1)
QUANTILES = (0.1, 0.9)


def last_week(x: pd.DataFrame) -> np.ndarray:
    return x["lag_168"].to_numpy() * x["level"].to_numpy()


def _design(x: pd.DataFrame) -> np.ndarray:
    """Hinge functions let demand rise in both heat and cold."""
    cols = [x[c] for c in ("lag_48", "lag_168", "last_day", "morning", "temp_change_48", "temp_change_168",
                           "holiday", "near_holiday")]
    for name in ("temp", "temp_mean_24"):
        cols += [x[name]] + [(x[name] - k).clip(lower=0) for k in (5, 12, 18, 24, 30)]
    cols += [np.sin(2 * np.pi * k * x["day_of_year"] / 365.25) for k in (1, 2)]
    cols += [np.cos(2 * np.pi * k * x["day_of_year"] / 365.25) for k in (1, 2)]
    cols += [x["weekday"] == d for d in range(6)]
    return np.column_stack([np.asarray(c, dtype=float) for c in cols])


def linear(x: pd.DataFrame, y: pd.Series, new: pd.DataFrame) -> np.ndarray:
    """A separate ridge regression for each hour of the day."""
    out = np.full(len(new), np.nan)
    a, b = _design(x), _design(new)
    for hour in range(24):
        fit = (x["hour"] == hour).to_numpy() & np.isfinite(a).all(axis=1)
        use = (new["hour"] == hour).to_numpy() & np.isfinite(b).all(axis=1)
        if fit.sum() < 60 or not use.any():
            continue
        scale = StandardScaler().fit(a[fit])
        out[use] = Ridge(alpha=5.0).fit(scale.transform(a[fit]), y[fit]).predict(scale.transform(b[use]))
    return out


def boosted(x: pd.DataFrame, y: pd.Series, new: pd.DataFrame, quantile: float | None = None, jobs: int = 2) -> np.ndarray:
    objective = {"objective": "regression_l1"} if quantile is None else {"objective": "quantile", "alpha": quantile}
    drop = ["level"]
    return lgb.LGBMRegressor(**LGB, **objective, n_jobs=jobs).fit(x.drop(columns=drop), y).predict(new.drop(columns=drop))


def fit_predict(x: pd.DataFrame, y: pd.Series, new: pd.DataFrame, quantiles: bool = True) -> pd.DataFrame:
    """Forecasts in megawatts."""
    good = y.notna() & x["temp"].notna()
    x, y = x[good], y[good]
    level = new["level"].to_numpy()
    out = pd.DataFrame(index=new.index)
    out["last_week"] = last_week(new)
    out["linear"] = np.exp(linear(x, y, new)) * level
    out["boosted"] = np.exp(boosted(x, y, new)) * level
    if quantiles:
        for q in QUANTILES:
            out[f"q{int(q * 100)}"] = np.exp(boosted(x, y, new, q)) * level
        # The three fits are separate and can cross, so widen the interval to hold the forecast.
        ends = out[["q10", "q90", "boosted"]]
        out["q10"], out["q90"] = ends.min(axis=1), ends.max(axis=1)
    out.loc[new["temp"].isna(), out.columns != "last_week"] = np.nan
    return out
