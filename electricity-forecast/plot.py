"""Chart: monthly error of the model against ERCOT, and the week of the highest demand in the test period."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from forecast.data import TZ  # noqa: E402

HERE = Path(__file__).parent
MODEL, ERCOT = "#2a78d6", "#eb6834"
INK, INK_2, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
SURFACE, SHADE, BAND = "#fcfcfb", "#f0efec", "#cde2fb"


def _style(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main() -> None:
    parts = [pd.read_csv(HERE / "data" / f"predictions_{p}.csv", index_col=0, parse_dates=True) for p in ("development", "test")]
    frame = pd.concat(parts)
    frame.index = frame.index.tz_convert(TZ).tz_localize(None)

    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10, 7.8))
    fig.patch.set_facecolor(SURFACE)
    for ax in (top, bottom):
        _style(ax)

    top.axvspan(pd.Timestamp("2022-01-01"), pd.Timestamp("2024-01-01"), color=SHADE, zorder=0)
    for column, color, name in (("boosted", MODEL, "This model"), ("ercot_forecast", ERCOT, "ERCOT's own forecast")):
        error = (frame[column] - frame["actual"]).abs() / frame["actual"] * 100
        by_month = error.resample("MS")
        monthly = by_month.mean().where(by_month.count() >= 15 * 24)  # January 2024 has five scored days
        top.plot(monthly.index + pd.Timedelta(days=14), monthly, color=color, linewidth=2, label=name)
    top.set_ylim(0)
    top.set_xlim(pd.Timestamp("2022-01-01"), pd.Timestamp("2026-12-15"))
    top.xaxis.set_major_locator(mdates.YearLocator())
    top.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for label in top.get_xticklabels():
        label.set_horizontalalignment("left")
    top.yaxis.set_major_formatter(lambda v, _: f"{v:g}%")
    top.set_title("Average hourly error by month (mean absolute percentage error)", loc="left", fontsize=11, color=INK, pad=10)
    top.text(pd.Timestamp("2022-01-20"), 0.04, "Development: design choices made here", transform=top.get_xaxis_transform(), fontsize=9, color=INK_2)
    top.text(pd.Timestamp("2024-01-20"), 0.04, "Held-out test: scored once", transform=top.get_xaxis_transform(), fontsize=9, color=INK_2)
    top.legend(loc="upper right", frameon=False, fontsize=9, labelcolor=INK_2, ncols=2)

    peak = parts[1]["actual"].idxmax().tz_convert(TZ).tz_localize(None).normalize()
    week = frame[(frame.index >= peak - pd.Timedelta(days=3)) & (frame.index < peak + pd.Timedelta(days=4))] / 1000
    bottom.fill_between(week.index, week["q10"], week["q90"], color=BAND, linewidth=0, label="Model's 80% interval")
    bottom.plot(week.index, week["actual"], color=INK, linewidth=2, label="Actual demand")
    bottom.plot(week.index, week["boosted"], color=MODEL, linewidth=2, label="This model")
    bottom.plot(week.index, week["ercot_forecast"], color=ERCOT, linewidth=2, label="ERCOT's own forecast")
    bottom.set_ylim(top=week.to_numpy().max() + 11)
    bottom.set_xlim(week.index[0], week.index[-1])
    bottom.yaxis.set_major_formatter(lambda v, _: f"{v:g} GW")
    bottom.xaxis.set_major_locator(mdates.DayLocator())
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%a %b %d"))
    bottom.set_title(f"The week around the highest demand in the test period, {peak:%B} {peak.day}, {peak.year}",
                     loc="left", fontsize=11, color=INK, pad=10)
    bottom.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK_2, ncols=4)

    fig.text(0.01, 0.005, "January 2024 is left out: the weather archive has a gap, so only five days could be scored.\n"
             "Sources: U.S. Energy Information Administration (demand and ERCOT forecast); Open-Meteo (archived GFS weather forecasts).",
             fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.035, 1, 1), h_pad=2)
    fig.savefig(HERE / "electricity-forecast.png", dpi=160, facecolor=SURFACE)


if __name__ == "__main__":
    main()
