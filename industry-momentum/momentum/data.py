"""Download and parse monthly data from the Kenneth R. French Data Library.

Industry portfolios are used instead of individual stocks because they have no
survivorship bias: an industry's return series covers every firm that was
listed in that industry at the time, including firms that later delisted.
"""

from __future__ import annotations

import io
import re
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

BASE_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = {
    "industries": "49_Industry_Portfolios_CSV.zip",
    "factors": "F-F_Research_Data_Factors_CSV.zip",
    "momentum": "F-F_Momentum_Factor_CSV.zip",
}
MISSING = (-99.99, -999.0)


def _fetch(name: str, cache_dir: Path, refresh: bool) -> str:
    """Return the CSV text inside one French zip, downloading it if needed."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / FILES[name]
    if refresh or not path.exists():
        request = urllib.request.Request(
            BASE_URL + FILES[name], headers={"User-Agent": "industry-momentum-research"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            path.write_bytes(response.read())
    with zipfile.ZipFile(path) as archive:
        member = archive.namelist()[0]
        return archive.read(member).decode("latin-1")


def parse_first_monthly_block(text: str) -> pd.DataFrame:
    """Parse the first table of YYYYMM rows in a French CSV.

    Each file stacks several tables (monthly, annual, equal-weighted, ...). The
    first block of six-digit dates is the monthly value-weighted table. Returns
    are converted from percent to decimals and missing codes become NaN.
    """
    lines = text.splitlines()
    header = None
    rows: list[list[str]] = []
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.split(",")]
        if re.fullmatch(r"\d{6}", cells[0]):
            if header is None:
                header = [c.strip() for c in lines[i - 1].split(",")][1:]
            rows.append(cells)
        elif rows:
            break
    if header is None:
        raise ValueError("No monthly table found")
    frame = pd.DataFrame(
        [[float(x) for x in r[1:]] for r in rows],
        index=pd.PeriodIndex([r[0] for r in rows], freq="M"),
        columns=header,
    )
    frame = frame.replace(list(MISSING), np.nan) / 100.0
    frame.index.name = "month"
    return frame


def crsp_vintage(text: str) -> str:
    """Return the CRSP database vintage named in a file's header, e.g. '202609'."""
    match = re.search(r"(\d{6}) CRSP database", text)
    return match.group(1) if match else "unknown"


def load(cache_dir: Path, refresh: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Return (industry returns, factors incl. Mom and RF, CRSP vintage)."""
    industry_text = _fetch("industries", cache_dir, refresh)
    industries = parse_first_monthly_block(industry_text)
    factors = parse_first_monthly_block(_fetch("factors", cache_dir, refresh))
    mom = parse_first_monthly_block(_fetch("momentum", cache_dir, refresh))
    factors = factors.join(mom, how="inner")
    return industries, factors, crsp_vintage(industry_text)
