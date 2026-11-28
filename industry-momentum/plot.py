"""Chart: growth of $1 and rolling Sharpe for industry vs. stock momentum."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

INDUSTRY = "#2a78d6"
STOCK = "#eb6834"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
SURFACE = "#fcfcfb"
SHADE = "#f0efec"
ROLLING = 120  # months


def _style(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axvspan(pd.Timestamp("1963-07-01"), pd.Timestamp("1995-06-30"), color=SHADE, zorder=0)


def draw(industry_net: pd.Series, stock_mom: pd.Series, label: str, out: Path) -> None:
    industry_net = industry_net.loc["1928-01":]
    stock_mom = stock_mom.loc["1928-01":]
    x = industry_net.index.to_timestamp()

    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(10, 7.5), sharex=True, gridspec_kw={"height_ratios": [1.1, 1]}
    )
    fig.patch.set_facecolor(SURFACE)
    for ax in (top, bottom):
        _style(ax)

    wealth = (1 + industry_net).cumprod()
    top.plot(x, wealth, color=INDUSTRY, linewidth=2)
    top.set_yscale("log")
    top.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:g}"))
    top.set_title(
        f"Growth of $1, industry momentum long-short, net of 10 bp costs ({label})",
        loc="left", fontsize=11, color=INK, pad=10,
    )
    top.text(pd.Timestamp("1964-06-01"), 0.97, "Discovery window\n(parameters chosen here)",
             transform=top.get_xaxis_transform(), va="top", fontsize=9, color=INK_2)

    for series, color, name, nudge in ((industry_net, INDUSTRY, "Industry momentum (net)", 6),
                                       (stock_mom, STOCK, "Stock momentum factor (gross)", -6)):
        rolling = series.rolling(ROLLING).mean() / series.rolling(ROLLING).std() * np.sqrt(12)
        bottom.plot(series.index.to_timestamp(), rolling, color=color, linewidth=2, label=name)
        last = rolling.dropna()
        bottom.annotate(f"{last.iloc[-1]:.2f}", (last.index[-1].to_timestamp(), last.iloc[-1]),
                        xytext=(6, nudge), textcoords="offset points", va="center",
                        fontsize=9, color=INK_2)
    bottom.axhline(0, color="#c3c2b7", linewidth=1)
    bottom.set_title("Rolling 10-year Sharpe ratio", loc="left", fontsize=11, color=INK, pad=10)
    bottom.legend(loc="upper right", frameon=False, fontsize=9, labelcolor=INK_2)
    bottom.xaxis.set_major_locator(mdates.YearLocator(10))
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    fig.text(0.01, 0.005,
             "Source: Kenneth R. French Data Library (49 value-weighted industries; Mom factor). "
             "Shaded: July 1963 to June 1995.",
             fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(out, dpi=160, facecolor=SURFACE)
    plt.close(fig)
