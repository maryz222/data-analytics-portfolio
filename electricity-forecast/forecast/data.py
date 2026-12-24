"""Hourly ERCOT demand, ERCOT's own day-ahead forecast, and archived weather forecasts.

Every timestamp is the UTC *start* of the hour. EIA labels hours by their end,
so one hour is subtracted on the way in.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

RAW = Path(__file__).parents[1] / "data" / "raw"
TZ = "America/Chicago"
EIA = "https://api.eia.gov/v2/electricity/rto/region-data/data/"
PREVIOUS_RUNS = "https://previous-runs-api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"

# Metro population in millions (2020 Census, rounded), used as weights.
CITIES = {
    "dallas": (32.78, -96.80, 7.6),
    "houston": (29.76, -95.37, 7.1),
    "san_antonio": (29.42, -98.49, 2.6),
    "austin": (30.27, -97.74, 2.3),
    "mcallen": (26.20, -98.23, 0.9),
    "midland": (32.00, -102.08, 0.3),
}
# A run at least two days old was always issued before 10 a.m. the day before
# delivery. "previous_day1" is not: for a 9 p.m. hour it was issued at about
# 9 p.m. the evening before, after the forecast is due.
SAFE_LEADS = (2, 3, 4)
ARCHIVE_STARTS = "2021-03-25"  # first archived weather forecast


def _get(url: str, params: dict | None = None, tries: int = 4) -> bytes:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "demand-forecast-research"})
            with urllib.request.urlopen(request, timeout=180) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < tries - 1:  # Open-Meteo limits calls per minute
                time.sleep(61)
                continue
            if error.code < 500 or attempt == tries - 1:  # a refusal will not change on retry
                raise
            time.sleep(2**attempt * 3)
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2**attempt * 3)
    raise AssertionError


def _get_eia(params: dict) -> bytes:
    """Call the EIA API with curl. EIA's server refuses Python's built-in client with a 403.

    The address goes in on standard input so the key never shows in the process list or an error.
    """
    url = f"{EIA}?{urllib.parse.urlencode({'api_key': _api_key(), **params})}"
    done = subprocess.run(["curl", "-sS", "--fail", "--retry", "3", "--max-time", "120", "-K", "-"],
                          input=f'url = "{url}"\n'.encode(), capture_output=True)
    if done.returncode:
        raise RuntimeError(f"EIA request failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def _api_key() -> str:
    """Read EIA_API_KEY from the environment, or from the git-ignored .env file."""
    if os.environ.get("EIA_API_KEY"):
        return os.environ["EIA_API_KEY"].strip()
    env = RAW.parents[1] / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "EIA_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    raise SystemExit("No EIA key found. Get a free one at eia.gov/opendata and put EIA_API_KEY=... in .env")


def _quarters(first: str, last: str) -> list[tuple[str, str]]:
    starts = pd.date_range(pd.Timestamp(first).to_period("Q").start_time, last, freq="QS")
    return [(str(s.date()), str((s + pd.offsets.QuarterEnd(0)).date())) for s in starts]


def _region_data(first: str, last: str, cache: bool = True) -> pd.DataFrame:
    """One quarter of ERCOT demand (D) and day-ahead forecast (DF) from the EIA API."""
    path = RAW / f"eia_{first}_{last}.json"
    if cache and path.exists():
        rows = json.loads(path.read_text())
    else:
        reply = json.loads(_get_eia({
            "frequency": "hourly", "data[0]": "value", "facets[respondent][]": "ERCO",
            "facets[type][0]": "D", "facets[type][1]": "DF",
            "start": f"{first}T01", "end": f"{pd.Timestamp(last) + pd.Timedelta(days=1):%Y-%m-%d}T00",
            "sort[0][column]": "period", "sort[0][direction]": "asc", "length": 5000,
        }))["response"]
        rows = [[r["period"], r["type"], r["value"]] for r in reply["data"]]
        if len(rows) != int(reply["total"]):
            raise RuntimeError(f"EIA returned {len(rows)} of {reply['total']} rows for {first}")
        # A quarter that is still running must be downloaded again next time.
        if cache and pd.Timestamp(last) < pd.Timestamp.now() - pd.Timedelta(days=3):
            path.write_text(json.dumps(rows))
    frame = pd.DataFrame(rows, columns=["period", "type", "value"])
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame["period"] = pd.to_datetime(frame["period"], format="%Y-%m-%dT%H", utc=True) - pd.Timedelta(hours=1)
    return frame.pivot(index="period", columns="type", values="value").rename(
        columns={"D": "demand", "DF": "ercot_forecast"})


def load_demand(first: str, last: str) -> pd.DataFrame:
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        frame = pd.concat(pool.map(lambda q: _region_data(*q), _quarters(first, last))).sort_index()
    frame = frame.reindex(pd.date_range(frame.index[0], frame.index[-1], freq="h"))
    return frame[["demand", "ercot_forecast"]]


def _weather(url: str, city: str, variables: list[str], start: str, end: str, tag: str, **extra) -> pd.DataFrame:
    path = RAW / f"{tag}_{city}_{start}_{end}.json"
    if not path.exists():
        lat, lon, _ = CITIES[city]
        reply = _get(url, dict(latitude=lat, longitude=lon, timezone="UTC", start_date=start,
                               end_date=end, hourly=",".join(variables), **extra))
        # A span that is still running must be downloaded again next time.
        if pd.Timestamp(end) < pd.Timestamp.now() - pd.Timedelta(days=3):
            path.write_bytes(reply)
    else:
        reply = path.read_bytes()
    hourly = json.loads(reply)["hourly"]
    return pd.DataFrame(hourly, index=pd.to_datetime(hourly.pop("time"), utc=True)).astype(float)


def _by_year(fetch, first: str, last: str) -> dict[str, pd.DataFrame]:
    spans = [(max(first, f"{y}-01-01"), min(last, f"{y}-12-31")) for y in range(int(first[:4]), int(last[:4]) + 1)]
    jobs = [(city, *span) for city in CITIES for span in spans]
    with ThreadPoolExecutor(2) as pool:
        parts = list(pool.map(lambda job: fetch(*job), jobs))
    return {c: pd.concat([p for (city, *_), p in zip(jobs, parts) if city == c]) for c in CITIES}


def load_forecast_temperature(first: str, last: str) -> pd.DataFrame:
    """GFS temperature by city, from the newest run that is at least two days old."""
    names = [f"temperature_2m_previous_day{k}" for k in SAFE_LEADS]
    raw = _by_year(lambda c, a, b: _weather(PREVIOUS_RUNS, c, names, a, b, "gfs", models="gfs_global"), first, last)
    out = {}
    for city, frame in raw.items():
        filled = frame[names[0]]
        for name in names[1:]:
            filled = filled.fillna(frame[name])
        out[city] = filled
    return pd.DataFrame(out)


def load_temperature(first: str, last: str) -> pd.DataFrame:
    """Forecast temperature, extended back with observed weather for the years before the archive.

    The observed part ends in March 2021, so it is only ever training data: it was
    already history when the first scored forecast was due.
    """
    seam = pd.Timestamp(ARCHIVE_STARTS, tz="UTC")
    observed = load_actual_temperature(first, "2021-12-31")
    forecast = load_forecast_temperature("2021-01-01", last)
    return pd.concat([observed[observed.index < seam], forecast[forecast.index >= seam]])


def load_actual_temperature(first: str, last: str) -> pd.DataFrame:
    """Observed-weather reanalysis (ERA5). For early training years, and to measure how much it flatters a model."""
    raw = _by_year(lambda c, a, b: _weather(ARCHIVE, c, ["temperature_2m"], a, b, "era5"), first, last)
    return pd.DataFrame({c: f["temperature_2m"] for c, f in raw.items()})
