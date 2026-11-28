"""Cross-sectional industry momentum: signals, weights, turnover and costs.

Timing convention: a row labelled month t holds the weights held *during*
month t. They are formed at the end of month t-1 from returns observed through
month t-1-skip, so no return from month t (or later) can affect them.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

MIN_INDUSTRIES = 10  # do not trade a month with a thinner cross-section


@dataclass(frozen=True)
class Spec:
    lookback: int  # formation window in months (J)
    skip: int  # months skipped between formation window and holding month
    fraction: float  # share of eligible industries held long and short

    @property
    def label(self) -> str:
        return f"J={self.lookback}, skip={self.skip}, top/bottom {self.fraction:.0%}"


@dataclass
class Result:
    weights: pd.DataFrame
    gross: pd.Series  # monthly return of the zero-cost long-short portfolio
    turnover: pd.Series  # sum of absolute trades per $1 of capital

    def net(self, cost_bps: float) -> pd.Series:
        """Monthly return after a one-way cost of `cost_bps` per dollar traded."""
        return self.gross - self.turnover * cost_bps / 10_000


def momentum_scores(returns: pd.DataFrame, lookback: int, skip: int) -> pd.DataFrame:
    """Cumulative log return over the formation window, aligned to the holding month.

    The window must be complete; an industry with any missing month in it gets NaN.
    """
    log_returns = np.log1p(returns)
    window = log_returns.rolling(lookback, min_periods=lookback).sum()
    return window.shift(1 + skip)


def target_weights(returns: pd.DataFrame, scores: pd.DataFrame, fraction: float) -> pd.DataFrame:
    """Equal-weight long the top `fraction` of industries, short the bottom `fraction`.

    Eligibility uses only information available at formation: a complete score
    and a reported return in the month before the holding month.
    """
    eligible = scores.notna() & returns.shift(1).notna()
    ranks = scores.where(eligible).rank(axis=1, method="first")
    n = eligible.sum(axis=1)
    k = np.floor(n * fraction).clip(lower=1)
    long = ranks.gt(n - k, axis=0)
    short = ranks.le(k, axis=0)
    weights = long.astype(float).div(k, axis=0) - short.astype(float).div(k, axis=0)
    weights[n < MIN_INDUSTRIES] = 0.0
    return weights


def turnover(weights: pd.DataFrame, returns: pd.DataFrame, gross: pd.Series) -> pd.Series:
    """Dollars traded per $1 of capital to move from drifted to target weights.

    After month t-1, a position w_i grows to w_i * (1 + r_i) while capital grows
    to 1 + sum(w_i * r_i). Trading cost is charged on the gap between those
    drifted weights and the new targets, so holding a position costs nothing.
    """
    held = returns.fillna(0.0)
    drifted = (weights * (1 + held)).div(1 + gross, axis=0).shift(1).fillna(0.0)
    return (weights - drifted).abs().sum(axis=1)


def run(returns: pd.DataFrame, spec: Spec) -> Result:
    scores = momentum_scores(returns, spec.lookback, spec.skip)
    weights = target_weights(returns, scores, spec.fraction)
    # An industry that stops reporting mid-holding is treated as a zero return.
    gross = (weights * returns.fillna(0.0)).sum(axis=1)
    return Result(weights=weights, gross=gross, turnover=turnover(weights, returns, gross))


def grid() -> list[Spec]:
    """The full set of variants tried. Its size feeds the deflated Sharpe ratio."""
    return [
        Spec(lookback, skip, fraction)
        for lookback in (1, 3, 6, 9, 12)
        for skip in (0, 1)
        for fraction in (0.1, 0.2, 0.3)
    ]
