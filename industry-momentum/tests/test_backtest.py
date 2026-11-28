"""Checks that guard the backtest against the usual ways it could lie.

Run with `python -m unittest discover tests` (pytest also works).
"""

import unittest

import numpy as np
import pandas as pd

from momentum import backtest as bt
from momentum import data
from momentum import stats as st


def fake_returns(months: int = 120, industries: int = 20, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    index = pd.period_range("2000-01", periods=months, freq="M")
    return pd.DataFrame(rng.normal(0.01, 0.05, (months, industries)), index=index,
                        columns=[f"I{i}" for i in range(industries)])


class NoLookahead(unittest.TestCase):
    def test_weights_ignore_current_and_future_returns(self):
        returns = fake_returns()
        spec = bt.Spec(lookback=6, skip=0, fraction=0.2)
        base = bt.run(returns, spec).weights
        t = 60
        shocked = returns.copy()
        shocked.iloc[t:] = fake_returns(seed=99).iloc[t:].to_numpy() * 3
        changed = bt.run(shocked, spec).weights
        pd.testing.assert_frame_equal(base.iloc[: t + 1], changed.iloc[: t + 1])

    def test_skip_month_excludes_most_recent_return(self):
        returns = fake_returns()
        spec = bt.Spec(lookback=6, skip=1, fraction=0.2)
        base = bt.run(returns, spec).weights
        t = 60
        shocked = returns.copy()
        shocked.iloc[t - 1] = 5.0  # the month right before holding month t
        pd.testing.assert_series_equal(base.iloc[t], bt.run(shocked, spec).weights.iloc[t])

    def test_industry_missing_last_month_is_not_held(self):
        returns = fake_returns()
        returns.iloc[59, 0] = np.nan
        weights = bt.run(returns, bt.Spec(1, 0, 0.5)).weights
        self.assertEqual(weights.iloc[60, 0], 0.0)


class Portfolio(unittest.TestCase):
    def test_dollar_neutral_and_equal_weighted(self):
        weights = bt.run(fake_returns(), bt.Spec(3, 0, 0.2)).weights.iloc[10:]
        np.testing.assert_allclose(weights.clip(lower=0).sum(axis=1), 1.0)
        np.testing.assert_allclose(weights.clip(upper=0).sum(axis=1), -1.0)
        self.assertTrue(((weights > 0).sum(axis=1) == 4).all())  # 20% of 20

    def test_buys_winners(self):
        returns = fake_returns()
        returns["I0"] = 0.10  # always the best performer
        weights = bt.run(returns, bt.Spec(3, 0, 0.2)).weights
        self.assertTrue((weights["I0"].iloc[10:] > 0).all())

    def test_no_trades_when_drifted_weights_equal_targets(self):
        index = pd.period_range("2000-01", periods=5, freq="M")
        weights = pd.DataFrame({"A": [0.5] * 5, "B": [-0.5] * 5}, index=index)
        returns = pd.DataFrame(0.0, index=index, columns=["A", "B"])
        gross = (weights * returns).sum(axis=1)
        trades = bt.turnover(weights, returns, gross)
        self.assertAlmostEqual(trades.iloc[0], 1.0)  # building the book
        np.testing.assert_allclose(trades.iloc[1:], 0.0)

    def test_drift_creates_rebalancing_trades(self):
        index = pd.period_range("2000-01", periods=2, freq="M")
        weights = pd.DataFrame({"A": [1.0, 1.0], "B": [-1.0, -1.0]}, index=index)
        returns = pd.DataFrame({"A": [0.10, 0.0], "B": [0.0, 0.0]}, index=index)
        gross = (weights * returns).sum(axis=1)
        trades = bt.turnover(weights, returns, gross)
        # Capital 1.10; drifted A = 1.1/1.1 = 1, B = -1/1.1. Re-levering B costs 1 - 1/1.1.
        self.assertAlmostEqual(trades.iloc[1], 1 - 1 / 1.1)

    def test_costs_reduce_returns_by_turnover(self):
        res = bt.run(fake_returns(), bt.Spec(3, 0, 0.2))
        np.testing.assert_allclose(res.gross - res.net(25), res.turnover * 0.0025)


class Statistics(unittest.TestCase):
    def test_break_even_cost_zeroes_mean_net_return(self):
        res = bt.run(fake_returns(), bt.Spec(3, 0, 0.2))
        cost = st.break_even_cost_bps(res.gross, res.turnover)
        self.assertAlmostEqual(res.net(cost).mean(), 0.0)

    def test_deflated_sharpe_penalizes_more_trials(self):
        r = pd.Series(np.random.default_rng(1).normal(0.01, 0.04, 400))
        few = st.deflated_sharpe(r, np.array([0.05, 0.10, 0.15]))
        many = st.deflated_sharpe(r, np.linspace(-0.1, 0.2, 100))
        self.assertLess(many, few)
        self.assertLess(few, st.probabilistic_sharpe(r))

    def test_probabilistic_sharpe_of_strong_series_is_near_one(self):
        r = pd.Series(np.random.default_rng(2).normal(0.02, 0.02, 600))
        self.assertGreater(st.probabilistic_sharpe(r), 0.999)


class Parsing(unittest.TestCase):
    def test_reads_first_monthly_block_and_missing_codes(self):
        text = "header\n\n,A,B\n202001, 1.00, -99.99\n202002, -2.00, 3.00\n\n Annual\n,A,B\n2020, 5,5\n"
        frame = data.parse_first_monthly_block(text)
        self.assertEqual(len(frame), 2)
        self.assertAlmostEqual(frame.loc["2020-02", "A"], -0.02)
        self.assertTrue(np.isnan(frame.loc["2020-01", "B"]))


if __name__ == "__main__":
    unittest.main()
