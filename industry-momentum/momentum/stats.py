"""Performance statistics, overfitting adjustments and factor attribution."""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

EULER_GAMMA = 0.5772156649015329


def sharpe(r: pd.Series, periods: int = 12) -> float:
    """Annualized Sharpe ratio of a zero-cost (already excess) return series."""
    r = r.dropna()
    return float(r.mean() / r.std(ddof=1) * np.sqrt(periods))


def annual_return(r: pd.Series) -> float:
    return float(r.dropna().mean() * 12)


def annual_vol(r: pd.Series) -> float:
    return float(r.dropna().std(ddof=1) * np.sqrt(12))


def max_drawdown(r: pd.Series) -> float:
    wealth = (1 + r.dropna()).cumprod()
    return float((wealth / wealth.cummax() - 1).min())


def break_even_cost_bps(gross: pd.Series, turnover: pd.Series) -> float:
    """One-way cost per dollar traded at which the average net return is zero."""
    return float(gross.mean() / turnover.mean() * 10_000)


def probabilistic_sharpe(r: pd.Series, benchmark_sr: float = 0.0) -> float:
    """P(true monthly Sharpe > benchmark), adjusting for skew and fat tails.

    Bailey and Lopez de Prado (2012). Sharpe ratios here are per month, not
    annualized.
    """
    r = r.dropna()
    sr = r.mean() / r.std(ddof=1)
    skew = stats.skew(r)
    kurt = stats.kurtosis(r, fisher=False)
    denom = np.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr**2)
    return float(stats.norm.cdf((sr - benchmark_sr) * np.sqrt(len(r) - 1) / denom))


def expected_max_sharpe(trial_sharpes: np.ndarray) -> float:
    """Expected best monthly Sharpe among N trials if every true Sharpe were zero."""
    n = len(trial_sharpes)
    if n < 2:
        return 0.0
    sd = np.std(trial_sharpes, ddof=1)
    return float(
        sd
        * (
            (1 - EULER_GAMMA) * stats.norm.ppf(1 - 1 / n)
            + EULER_GAMMA * stats.norm.ppf(1 - 1 / (n * np.e))
        )
    )


def deflated_sharpe(r: pd.Series, trial_sharpes: np.ndarray) -> float:
    """Deflated Sharpe ratio (Bailey and Lopez de Prado, 2014).

    The probability that the selected strategy's true Sharpe is positive, after
    accounting for having picked the best of `trial_sharpes` (monthly units).
    """
    return probabilistic_sharpe(r, expected_max_sharpe(np.asarray(trial_sharpes)))


def factor_regression(r: pd.Series, factors: pd.DataFrame, lags: int = 6) -> dict[str, float]:
    """Regress returns on Mkt-RF, SMB, HML and Mom with Newey-West errors.

    The long-short portfolio is self-financing, so its return is already an
    excess return and the risk-free rate is not subtracted.
    """
    cols = ["Mkt-RF", "SMB", "HML", "Mom"]
    data = pd.concat([r.rename("y"), factors[cols]], axis=1, join="inner").dropna()
    model = sm.OLS(data["y"], sm.add_constant(data[cols])).fit(
        cov_type="HAC", cov_kwds={"maxlags": lags}
    )
    return {
        "alpha_annual": float(model.params["const"] * 12),
        "alpha_t": float(model.tvalues["const"]),
        "mom_beta": float(model.params["Mom"]),
        "mom_t": float(model.tvalues["Mom"]),
        "mkt_beta": float(model.params["Mkt-RF"]),
        "r2": float(model.rsquared),
    }
