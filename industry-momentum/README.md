# Industry momentum | Does it survive costs, overfitting checks and publication?

**Research question**  
Buying the past year's best-performing industries and shorting the worst was a well-documented anomaly in 1963–1995. Does that edge survive realistic trading costs, an honest parameter search, and the decades after it was published?

**Conclusion**  
It survived costs and the parameter search inside the window where it was discovered, but not much else. The best of 30 variants earned a net Sharpe ratio of 0.83 from 1963 to 1995 and passed a deflated Sharpe test (0.97). After publication (2000–2026), the same rule earned 0.21, a 75% decline. A walk-forward version that chose parameters using only past data earned 0.18. In every period, the standard stock momentum factor explains about 60–70% of its monthly variation. Its remaining alpha was never statistically different from zero.

![Two charts. Top: growth of $1 in the industry momentum strategy, net of costs, rising steeply through the shaded 1963–1995 discovery window and flattening after 2008. Bottom: rolling 10-year Sharpe ratios for industry momentum and the stock momentum factor track each other closely and both fall from about 1.0 to about 0.2 after 2000.](industry-momentum.png)

## Recommendations

For a research team deciding whether to take this strategy further:

1. **Do not fund it as a standalone strategy on this evidence.** Its net Sharpe ratio since 2000 is 0.21, with a 60% drawdown and no significant alpha.
2. **Do not count it as diversification from stock momentum.** That one factor explains most of its movement, so holding both mostly adds to the same bet.
3. **Set a cost limit before any further work.** Since 2000 the average return reaches zero at 42 basis points per dollar traded. If real costs, including shorting, are near that level, stop.
4. **Discount published backtests.** Here the Sharpe ratio fell 75% after publication. Ask for post-publication results before relying on any published signal.

## Findings

**The in-sample result is real, not just a product of the search.** Testing 30 variants (formation windows of 1–12 months, with or without skipping the latest month, holding the top and bottom 10–30% of industries) inflates the best Sharpe ratio by chance. With these 30 trials, the expected best Sharpe ratio from pure noise was 0.46. The winner's 0.83 still gives a [deflated Sharpe ratio](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551) of 0.97, the probability that its true Sharpe ratio is above zero after the selection.

**Out of sample, the edge is much smaller.** The rule was chosen on 1963–1995 only. Applied to 1928–1963 it earned 0.26, with a 91% drawdown in the 1932 rebound. Applied to 2000–2026 it earned 0.21, with a 60% drawdown concentrated in the 2009 momentum crash. Prior research would have suggested a 6-month formation window. That pre-specified version, which involves no search at all, fell from 0.51 to 0.14.

**Costs now decide whether it is worth trading.** The strategy trades about 100% of its capital each month. Before publication it could absorb costs of 119 basis points per dollar traded before its average return fell to zero. Since 2000 that break-even cost is 42 basis points. At 25 basis points, a realistic cost for narrow industry ETFs including shorting, the post-2000 net Sharpe ratio is 0.11.

| Post-publication net Sharpe ratio | 0 bp | 10 bp | 25 bp | 50 bp |
|---|---:|---:|---:|---:|
| Best in discovery window | 0.27 | 0.21 | 0.11 | −0.05 |
| Pre-specified (6-month) | 0.23 | 0.14 | 0.01 | −0.22 |
| Walk-forward selection | 0.25 | 0.18 | 0.08 | −0.08 |

**It behaves like stock momentum, not a separate source of return.** Regressing net returns on the market, size, value and momentum factors with Newey-West standard errors gives a momentum beta of 0.73 to 1.01 (t-statistics of 7.8 to 23.8) and an annual alpha of 1–2% with t-statistics below 1 in every period. The regression shows the two strategies are closely linked. It cannot say which drives the other. Moskowitz and Grinblatt argued that industry effects explain much of stock momentum. The stock momentum factor itself fell from a Sharpe ratio of 0.85 in 1963–1995 to 0.14 after 2000.

**The parameter choice was stable.** Re-selecting each January using only past data picked the 12-month window in 49 of 54 years. The decline therefore reflects a weaker signal, not unstable parameters.

## Results by period

The strategy selected in the discovery window, at 10 basis points of one-way trading costs:

| Period | Net Sharpe | Net return / yr | Volatility / yr | Max drawdown | Break-even cost (bp) | Alpha / yr (t) |
|---|---:|---:|---:|---:|---:|---:|
| Earlier holdout, 1928–1963 | 0.26 | 5.4% | 20.8% | −91% | 55 | 1% (0.4) |
| **Discovery window, 1963–1995** | **0.83** | **12.0%** | **14.5%** | **−32%** | **119** | **2% (1.0)** |
| Publication lag, 1995–1999 | 1.11 | 19.2% | 17.3% | −14% | 187 | 6% (0.8) |
| Post-publication, 2000–2026 | 0.21 | 3.9% | 19.0% | −60% | 42 | 2% (0.9) |

All periods for all three selection methods are in [performance_by_period.csv](results/performance_by_period.csv).

## Method

**Data.** Monthly value-weighted returns for 49 industry portfolios and the Fama-French and momentum factors from the [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), CRSP vintage September 2026. Industry portfolios include every firm listed at the time, including firms that later failed, so the sample has no survivorship bias.

**Strategy.** At the end of each month, rank industries by cumulative return over the past *J* months, optionally skipping the most recent month. Go long the top fraction and short the bottom fraction in equal weights, $1 on each side, and hold for one month. Months with fewer than 10 eligible industries are not traded.

**Backtest safeguards.**
- *No lookahead.* Weights for month *t* use only returns through *t−1*. A unit test replaces all returns from month *t* onward and confirms that no weight up to *t* changes. Eligibility uses the prior month's data, so an industry is never selected because it is known to exist in the holding month.
- *Realistic turnover.* Positions drift with returns between rebalances, and costs are charged only on trades from drifted to target weights.
- *Out-of-sample discipline.* Parameters are chosen on July 1963 to June 1995, the sample of [Moskowitz and Grinblatt (1999)](https://doi.org/10.1111/0022-1082.00146). Earlier and later data are used only for evaluation. The walk-forward version re-selects every year using an expanding window of past data.
- *Multiple-testing correction.* All 30 variants are reported in [grid_search.csv](results/grid_search.csv), and their dispersion feeds the deflated Sharpe ratio in [overfitting_check.csv](results/overfitting_check.csv).

**Limitations.** Industry portfolios are not directly tradable. Sector ETFs cover only part of the 49 industries and have existed only since 1998, so costs are treated as an assumption and reported across a range. Interest on short-sale collateral, borrow fees and taxes are not modeled. The Sharpe ratios are for a zero-cost long-short portfolio.

## Reproduce

```bash
pip install -r requirements.txt
python run_analysis.py --plot          # downloads the data, writes results/ and the chart
python -m unittest discover tests      # 12 checks, including the lookahead test
```

| File | Contents |
|---|---|
| [momentum/backtest.py](momentum/backtest.py) | Signals, portfolio weights, drift-adjusted turnover, costs |
| [momentum/stats.py](momentum/stats.py) | Sharpe, drawdown, break-even cost, probabilistic and deflated Sharpe, factor regression |
| [momentum/data.py](momentum/data.py) | Downloads and parses the French data files |
| [run_analysis.py](run_analysis.py) | Grid search, walk-forward selection, period and cost tables |
| [tests/test_backtest.py](tests/test_backtest.py) | Lookahead, dollar neutrality, turnover arithmetic, statistics |

This is a research project, not investment advice.
