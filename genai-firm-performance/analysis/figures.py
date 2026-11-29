"""Paper Figures 1-6 and the README chart, from results/results.json and the panel.

Usage: python analysis/figures.py [data_dir]   (run analysis.py first)
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data"
FIGS = ROOT / "figures"
FIGS.mkdir(exist_ok=True)
res = json.load(open(ROOT / "results" / "results.json"))
panel = pd.read_csv(DATA / "panel.csv")
resid = pd.read_csv(DATA / "resid_2021.csv")

BLUE, RED = "#1a85ff", "#d41159"
plt.rcParams.update({"font.family": "Arial", "font.size": 11})


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=15)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e6e6e6", linestyle="--")
    ax.set_axisbelow(True)


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=161.5)
    plt.close(fig)


def coefs(key):
    r = res[key]
    years = sorted(int(k[1:]) for k, v in r.items() if k.startswith("x") and isinstance(v, dict))
    return years, [r[f"x{y}"]["b"] for y in years], [r[f"x{y}"]["se"] for y in years]


# Figures 1-2: event studies, as in the paper (coefficients per unit of exposure).
for key, title, ylabel, name in (
        ("roa_es", "Event study: ROA vs ChatGPT exposure", "Effect of ChatGPT exposure on ROA", "fig1"),
        ("revenue_growth_es", "Event study: Revenue growth vs ChatGPT exposure",
         "Effect of ChatGPT exposure on growth", "fig2")):
    years, b, se = coefs(key)
    fig, ax = plt.subplots(figsize=(6.5, 3.9))
    ax.errorbar(range(len(years)), b, yerr=[1.96 * s for s in se], fmt="o", color=BLUE, capsize=3, markersize=5)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.set_xticks(range(len(years)), [str(y) for y in years])
    style(ax, title, "Year (base = 2022)", ylabel)
    save(fig, FIGS / f"{name}.png")

# Figure 3: exposure across panel firms. Figure 4: within-industry residuals.
fig, ax = plt.subplots(figsize=(6.5, 3.9))
ax.hist(panel.groupby("gvkey").chatterji_chatgpt_usage.first(),
        bins=[0.40 + 0.02 * i for i in range(9)], color=BLUE, edgecolor="white")
style(ax, "Distribution of Firm-Level ChatGPT Exposure (Chatterji Index)",
      "Employment-weighted ChatGPT exposure", "Number of firms")
save(fig, FIGS / "fig3.png")
fig, ax = plt.subplots(figsize=(6.5, 3.9))
ax.hist(resid.resid, bins=30, color=BLUE, edgecolor="white")
style(ax, "Within-Industry ChatGPT Exposure (2021)", "Exposure minus 2-digit SIC industry mean", "Number of firms")
save(fig, FIGS / "fig4.png")

# Figures 5-6: top vs bottom tercile of exposure.
for col, title, ylabel, name, loc in (
        ("roa", "ROA for High vs Low ChatGPT Exposure Firms", "Mean ROA", "fig5", "center right"),
        ("growth", "Revenue Growth for High vs Low ChatGPT Exposure Firms", "Mean revenue growth", "fig6",
         "upper right")):
    fig, ax = plt.subplots(figsize=(6.5, 3.9))
    for grp, color, ls, label in (("low", BLUE, "-", "Low exposure"), ("high", RED, "--", "High exposure")):
        pts = [(y, res["terciles"][f"{grp}_{y}"][col]) for y in range(2018, 2025)
               if res["terciles"][f"{grp}_{y}"][col] is not None]
        ax.plot(*zip(*pts), color=color, linestyle=ls, label=label, linewidth=1.8)
    ax.axvline(2022, color="black", linestyle="--", linewidth=1)
    ax.legend(frameon=False, loc=loc)
    style(ax, title, "Year", ylabel)
    save(fig, FIGS / f"{name}.png")

# README chart: both event studies, scaled to one standard deviation of exposure.
sd = res["exposure"]["sd"]
INK, MUTED, GRID, SURFACE, SERIES = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb", "#2a78d6"
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
fig.patch.set_facecolor(SURFACE)
for ax, key, title in zip(axes, ("roa_es", "revenue_growth_es"), ("ROA", "Revenue growth")):
    years, b, se = coefs(key)
    years, b, se = years + [2022], b + [0.0], se + [0.0]
    order = sorted(range(len(years)), key=lambda i: years[i])
    years = [years[i] for i in order]
    b = [100 * sd * b[i] for i in order]
    ci = [100 * sd * 1.96 * se[i] for i in order]
    ax.set_facecolor(SURFACE)
    ax.axvspan(2022.5, 2024.5, color="#f0efec", zorder=0)
    ax.axhline(0, color="#c3c2b7", linewidth=1)
    ax.errorbar(years, b, yerr=ci, fmt="o", color=SERIES, ecolor=SERIES, elinewidth=2, capsize=0, markersize=8)
    ax.annotate("base year", (2022, 0), xytext=(0, -16), textcoords="offset points", ha="center",
                fontsize=9, color=MUTED)
    ax.text(2023.5, 0.97, "After ChatGPT", transform=ax.get_xaxis_transform(), ha="center", va="top",
            fontsize=9, color=MUTED)
    ax.set_title(f"{title}: exposed vs. less-exposed firms, relative to 2022", loc="left", fontsize=11, color=INK)
    ax.set_ylabel("Percentage points per 1 SD of exposure", fontsize=9, color=MUTED)
    ax.set_xticks(range(2018, 2025))
    ax.set_xlim(2017.5, 2024.5)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
fig.text(0.01, 0.01, "Event-study coefficients with 95% confidence intervals; firm and year fixed effects, "
         "standard errors clustered by firm. Revenue growth is undefined in 2018.", fontsize=8, color=MUTED)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(ROOT / "event-study.png", dpi=160, facecolor=SURFACE)
plt.close(fig)
print("figures saved")
