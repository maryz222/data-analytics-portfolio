"""Does industry momentum survive trading costs, overfitting checks and publication?

Usage:
    python run_analysis.py            # tables in results/
    python run_analysis.py --plot     # also redraws industry-momentum.png
    python run_analysis.py --refresh  # re-download the French data first
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from momentum import backtest as bt
from momentum import data
from momentum import stats as st

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
BASE_COST_BPS = 10.0
COSTS_BPS = (0.0, 5.0, 10.0, 25.0, 50.0)
PRESPECIFIED = bt.Spec(lookback=6, skip=0, fraction=0.2)  # the literature's headline design

# Moskowitz and Grinblatt (1999) studied July 1963 to July 1995. That window is
# the one used to choose parameters. Everything else is out of sample.
DISCOVERY = ("1963-07", "1995-06")
PERIODS = {
    "Earlier holdout (1928-1963)": ("1928-01", "1963-06"),
    "Discovery window (1963-1995)": DISCOVERY,
    "Publication lag (1995-1999)": ("1995-07", "1999-12"),
    "Post-publication (2000-2026)": ("2000-01", None),
}
WALK_FORWARD_START = 1973  # first year traded; needs ten years of selection history


def window(series: pd.Series | pd.DataFrame, start: str, end: str | None):
    return series.loc[start:end]


def period_table(name: str, result: bt.Result, factors: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for period, (start, end) in PERIODS.items():
        gross = window(result.gross, start, end)
        trades = window(result.turnover, start, end)
        if len(gross) < 24:  # e.g. walk-forward has no trades before 1973
            continue
        net = gross - trades * BASE_COST_BPS / 10_000
        reg = st.factor_regression(net, factors)
        rows.append(
            {
                "strategy": name,
                "period": period,
                "months": len(net),
                "net_return_annual": st.annual_return(net),
                "net_vol_annual": st.annual_vol(net),
                "net_sharpe": st.sharpe(net),
                "gross_sharpe": st.sharpe(gross),
                "max_drawdown": st.max_drawdown(net),
                "turnover_monthly": trades.mean(),
                "break_even_cost_bps": st.break_even_cost_bps(gross, trades),
                "alpha_annual": reg["alpha_annual"],
                "alpha_t": reg["alpha_t"],
                "mom_beta": reg["mom_beta"],
                "mom_t": reg["mom_t"],
                "factor_r2": reg["r2"],
            }
        )
    return pd.DataFrame(rows)


def walk_forward(results: dict[bt.Spec, bt.Result]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Each January, pick the spec with the best net Sharpe on all data since
    July 1963 and trade it for that calendar year. Returns (weights, picks)."""
    specs = list(results)
    net = pd.DataFrame({s: results[s].net(BASE_COST_BPS) for s in specs})
    weights = {s: results[s].weights for s in specs}
    last_year = net.index[-1].year
    chosen_weights = []
    picks = []
    for year in range(WALK_FORWARD_START, last_year + 1):
        history = net.loc[DISCOVERY[0] : f"{year - 1}-12"]
        scores = history.mean() / history.std(ddof=1)
        best = scores.idxmax()
        picks.append({"year": year, "spec": best.label, "trailing_sharpe": scores[best] * np.sqrt(12)})
        chosen_weights.append(weights[best].loc[f"{year}-01":f"{year}-12"])
    return pd.concat(chosen_weights), pd.DataFrame(picks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()

    industries, factors, vintage = data.load(ROOT / "data" / "raw", refresh=args.refresh)
    RESULTS.mkdir(exist_ok=True)
    specs = bt.grid()
    results = {spec: bt.run(industries, spec) for spec in specs}

    # 1. Every variant tried, scored on the discovery window only.
    rows = []
    for spec, res in results.items():
        net = window(res.net(BASE_COST_BPS), *DISCOVERY)
        rows.append(
            {
                "spec": spec.label,
                "lookback": spec.lookback,
                "skip": spec.skip,
                "fraction": spec.fraction,
                "discovery_net_sharpe": st.sharpe(net),
                "post_publication_net_sharpe": st.sharpe(
                    window(res.net(BASE_COST_BPS), *PERIODS["Post-publication (2000-2026)"])
                ),
                "discovery_turnover": window(res.turnover, *DISCOVERY).mean(),
            }
        )
    trials = pd.DataFrame(rows).sort_values("discovery_net_sharpe", ascending=False)
    trials.to_csv(RESULTS / "grid_search.csv", index=False, float_format="%.4f")

    selected = next(s for s in specs if s.label == trials.iloc[0]["spec"])
    monthly_trial_sharpes = trials["discovery_net_sharpe"].to_numpy() / np.sqrt(12)
    selected_net = window(results[selected].net(BASE_COST_BPS), *DISCOVERY)

    # 2. Walk-forward: choose parameters only from the past, every year.
    wf_weights, picks = walk_forward(results)
    wf_gross = (wf_weights * industries.loc[wf_weights.index].fillna(0.0)).sum(axis=1)
    wf_turnover = bt.turnover(wf_weights, industries.loc[wf_weights.index], wf_gross)
    walk = bt.Result(weights=wf_weights, gross=wf_gross, turnover=wf_turnover)
    picks.to_csv(RESULTS / "walk_forward_picks.csv", index=False, float_format="%.4f")

    # 3. Performance by period for the three ways of choosing a spec.
    table = pd.concat(
        [
            period_table(f"Best in discovery window ({selected.label})", results[selected], factors),
            period_table(f"Pre-specified ({PRESPECIFIED.label})", results[PRESPECIFIED], factors),
            period_table("Walk-forward selection", walk, factors),
        ]
    )
    table.to_csv(RESULTS / "performance_by_period.csv", index=False, float_format="%.4f")

    # 4. Cost sensitivity after publication.
    post = PERIODS["Post-publication (2000-2026)"]
    costs = pd.DataFrame(
        [
            {
                "strategy": name,
                "cost_bps": c,
                "post_publication_net_sharpe": st.sharpe(window(res.net(c), *post)),
                "post_publication_net_return_annual": st.annual_return(window(res.net(c), *post)),
            }
            for name, res in (
                ("Best in discovery window", results[selected]),
                ("Pre-specified", results[PRESPECIFIED]),
                ("Walk-forward selection", walk),
            )
            for c in COSTS_BPS
        ]
    )
    costs.to_csv(RESULTS / "cost_sensitivity.csv", index=False, float_format="%.4f")

    # 5. Overfitting check on the discovery-window winner.
    overfit = pd.DataFrame(
        [
            {
                "selected_spec": selected.label,
                "variants_tried": len(specs),
                "discovery_net_sharpe": st.sharpe(selected_net),
                "probabilistic_sharpe": st.probabilistic_sharpe(selected_net),
                "expected_max_sharpe_if_no_skill": st.expected_max_sharpe(monthly_trial_sharpes)
                * np.sqrt(12),
                "deflated_sharpe": st.deflated_sharpe(selected_net, monthly_trial_sharpes),
                "crsp_vintage": vintage,
            }
        ]
    )
    overfit.to_csv(RESULTS / "overfitting_check.csv", index=False, float_format="%.4f")

    pd.set_option("display.width", 200)
    print(f"Data: Kenneth French library, CRSP vintage {vintage}, "
          f"{industries.index[0]} to {industries.index[-1]}")
    print(overfit.T.to_string(header=False))
    print(table[["strategy", "period", "net_sharpe", "alpha_annual", "alpha_t", "mom_beta",
                 "break_even_cost_bps"]].round(2).to_string(index=False))

    if args.plot:
        from plot import draw

        draw(results[selected].net(BASE_COST_BPS), factors["Mom"], selected.label,
             ROOT / "industry-momentum.png")


if __name__ == "__main__":
    main()
