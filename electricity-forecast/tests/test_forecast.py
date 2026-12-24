import unittest

import numpy as np
import pandas as pd

from forecast import evaluate, features, models
from forecast.data import CITIES, TZ


def fake(days=120, start="2023-01-01"):
    index = pd.date_range(start, periods=days * 24, freq="h", tz="UTC")
    rng = np.random.default_rng(0)
    local = index.tz_convert(TZ)
    temp = pd.DataFrame({c: 20 + 8 * np.sin(local.hour / 24 * 2 * np.pi) + rng.normal(0, 1, len(index)) for c in CITIES}, index=index)
    demand = pd.Series(45_000 + 400 * temp["dallas"] + 300 * local.hour + rng.normal(0, 200, len(index)), index=index)
    return demand, temp


class Leakage(unittest.TestCase):
    def test_future_demand_never_changes_a_feature(self):
        """Scramble every hour after the cutoff. Forecast inputs must not move. Covers both clock changes."""
        demand, temp = fake(days=340)
        for day in ("2023-02-10", "2023-03-12", "2023-03-13", "2023-07-04", "2023-11-05", "2023-11-06"):
            hours = pd.date_range(day, pd.Timestamp(day) + pd.Timedelta(days=1), freq="h", tz=TZ, inclusive="left").tz_convert("UTC")
            cut = features.cutoff(hours)
            self.assertEqual(cut.nunique(), 1)
            changed = demand.copy()
            changed[changed.index > cut[0]] = 99_999.0
            pd.testing.assert_frame_equal(features.build(demand, temp, hours), features.build(changed, temp, hours))

    def test_newest_known_hour_does_matter(self):
        demand, temp = fake()
        hours = pd.date_range("2023-02-10", periods=24, freq="h", tz=TZ).tz_convert("UTC")
        changed = demand.copy()
        changed[features.cutoff(hours)[0]] *= 2
        self.assertFalse(features.build(demand, temp, hours).equals(features.build(changed, temp, hours)))

    def test_cutoff_is_8am_the_day_before(self):
        hours = pd.date_range("2023-07-04", periods=24, freq="h", tz=TZ).tz_convert("UTC")
        self.assertEqual(set(features.cutoff(hours).tz_convert(TZ)), {pd.Timestamp("2023-07-03 08:00", tz=TZ)})

    def test_training_stops_before_the_forecast_month(self):
        """Changing demand from two days before a month onward must not change that month's fit."""
        demand, temp = fake(days=100)
        x = features.build(demand, temp, demand.index[400:])
        y = features.relative(demand, x)
        start, end = (pd.Timestamp(d, tz=TZ).tz_convert("UTC") for d in ("2023-03-01", "2023-04-01"))
        poisoned = y.copy()
        poisoned[poisoned.index >= start - pd.Timedelta(days=2)] = 5.0
        a = evaluate._month((x, y, start, end, False))
        b = evaluate._month((x, poisoned, start, end, False))
        pd.testing.assert_frame_equal(a, b)


class Statistics(unittest.TestCase):
    def setUp(self):
        self.actual, _ = fake(days=200)
        self.rng = np.random.default_rng(1)

    def noisy(self, sd):
        return self.actual + self.rng.normal(0, sd, len(self.actual))

    def test_perfect_forecast_scores_zero(self):
        result = evaluate.score(self.actual, self.actual)
        self.assertEqual(result["mape"], 0)
        self.assertEqual(result["daily_peak_mape"], 0)

    def test_known_error(self):
        result = evaluate.score(self.actual, self.actual * 1.02)
        self.assertAlmostEqual(result["mape"], 2.0)
        self.assertAlmostEqual(result["peak_hour_mape"], 2.0)

    def test_diebold_mariano_sees_real_gap_only(self):
        better, worse, same = self.noisy(500), self.noisy(1500), self.noisy(500)
        self.assertLess(evaluate.diebold_mariano(self.actual, better, worse)["t"], -5)
        self.assertGreater(evaluate.diebold_mariano(self.actual, better, same)["p"], 0.01)

    def test_coverage(self):
        self.assertAlmostEqual(evaluate.coverage(self.actual, self.noisy(0) - 1, self.actual + 1), 1.0)
        self.assertAlmostEqual(evaluate.coverage(self.actual, self.actual + 1, self.actual + 2), 0.0)


class Interval(unittest.TestCase):
    def setUp(self):
        self.actual = pd.Series(50_000.0, pd.date_range("2023-01-01", "2023-08-01", freq="h", tz=TZ).tz_convert("UTC"))
        middle = self.actual + np.random.default_rng(2).normal(0, 1000, len(self.actual))
        self.out = pd.DataFrame({"boosted": middle, "q10": middle - 300, "q90": middle + 300})

    def test_calibration_fixes_a_narrow_interval(self):
        out = evaluate.calibrate(self.out, self.actual)
        late = out.index >= pd.Timestamp("2023-04-01", tz=TZ)
        self.assertLess(evaluate.coverage(self.actual[late], self.out["q10"][late], self.out["q90"][late]), 0.4)
        self.assertAlmostEqual(evaluate.coverage(self.actual[late], out["q10"][late], out["q90"][late]), 0.8, delta=0.04)

    def test_calibration_uses_only_the_past(self):
        june = pd.Timestamp("2023-06-01", tz=TZ)
        changed = self.actual.where(self.actual.index < june - pd.Timedelta(days=2), 90_000.0)
        a, b = (evaluate.calibrate(self.out, actual) for actual in (self.actual, changed))
        before_july = a.index < pd.Timestamp("2023-07-01", tz=TZ)
        pd.testing.assert_frame_equal(a[before_july], b[before_july])
        self.assertFalse(a[~before_july].equals(b[~before_july]))


class Models(unittest.TestCase):
    def test_models_beat_last_week_on_learnable_data(self):
        demand, temp = fake(days=120)
        x = features.build(demand, temp, demand.index[400:])
        out = models.fit_predict(x[:-480], features.relative(demand, x)[:-480], x[-480:])
        mape = {c: evaluate.score(demand[out.index], out[c])["mape"] for c in ("last_week", "linear", "boosted")}
        self.assertLess(mape["linear"], mape["last_week"])
        self.assertLess(mape["boosted"], mape["last_week"])
        self.assertTrue((out["q10"] <= out["boosted"]).all() and (out["boosted"] <= out["q90"]).all())


if __name__ == "__main__":
    unittest.main()
