"""Every regression and statistic in the paper, from the exported panel.

Usage: python analysis/analysis.py [data_dir]
Reads <data_dir>/panel.csv (default: data/), writes results/results.json and
<data_dir>/resid_2021.csv. Firm and year fixed effects, standard errors clustered
by firm, single-observation firms dropped (as Stata's reghdfe does).
"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyfixest as pf

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data"
df = pd.read_csv(DATA / "panel.csv")
df["gvkey"] = df["gvkey"].astype(str)
df["ind_year"] = np.where(df["industry_2digit"].isna(), None,
                          df["industry_2digit"].astype("Int64").astype(str) + "_" + df["year"].astype(str))
for e in ("chatterji_chatgpt_usage", "eloundou_exposure"):
    df[f"{e}_x_post"] = df[e] * df["post_chatgpt"]
for y in range(2018, 2025):
    if y != 2022:
        df[f"x{y}"] = df["chatterji_chatgpt_usage"] * (df["year"] == y)
        df[f"e{y}"] = df["eloundou_exposure"] * (df["year"] == y)
opts = dict(vcov={"CRV1": "gvkey"}, fixef_rm="singleton")
out = {}


def firms_used(fit, data):
    return int(data.loc[fit._data.index, "gvkey"].nunique())


def fit(name, fml, data=df):
    data = data.reset_index(drop=True)
    m = pf.feols(fml, data=data, **opts)
    res = {"n": int(m._N), "firms": firms_used(m, data), "r2": float(m._r2)}
    for t in m.coef().index:
        res[t] = {"b": float(m.coef()[t]), "se": float(m.se()[t]), "p": float(m.pvalue()[t])}
    out[name] = res
    return m


def joint_F(m, terms):
    idx = [m._coefnames.index(t) for t in terms]
    b = m.coef()[terms].to_numpy()
    V = m._vcov[np.ix_(idx, idx)]
    F = float(b @ np.linalg.solve(V, b)) / len(terms)
    k = m._data["gvkey"].nunique() - 1
    from scipy import stats
    return F, float(stats.f.sf(F, len(terms), k))


u, e = "chatterji_chatgpt_usage_x_post", "eloundou_exposure_x_post"
for y in ("roa", "revenue_growth"):
    fit(f"{y}_fe", f"{y} ~ {u} | gvkey + year")
    fit(f"{y}_assets", f"{y} ~ {u} + log_assets | gvkey + year")
    fit(f"{y}_indyear", f"{y} ~ {u} | gvkey + ind_year")
    fit(f"{y}_elo_fe", f"{y} ~ {e} | gvkey + year")
    fit(f"{y}_elo_indyear", f"{y} ~ {e} | gvkey + ind_year")
    big = df[df["total_assets"] >= 10]
    fit(f"{y}_big_fe", f"{y} ~ {u} | gvkey + year", big)
    fit(f"{y}_big_indyear", f"{y} ~ {u} | gvkey + ind_year", big)
    both = df.groupby("gvkey")["year"].agg(lambda s: (s <= 2022).any() and (s >= 2023).any())
    bal = df[df["gvkey"].isin(both[both].index)]
    fit(f"{y}_bal_fe", f"{y} ~ {u} | gvkey + year", bal)
    fit(f"{y}_bal_indyear", f"{y} ~ {u} | gvkey + ind_year", bal)
    years = [t for t in range(2018, 2025) if t != 2022 and not (y == "revenue_growth" and t == 2018)]
    for pre, tag in (("x", "es"), ("e", "es_elo")):
        terms = [f"{pre}{t}" for t in years]
        m = fit(f"{y}_{tag}", f"{y} ~ {' + '.join(terms)} | gvkey + year")
        F, p = joint_F(m, [t for t in terms if int(t[1:]) < 2022])
        out[f"{y}_{tag}"]["pre_F"], out[f"{y}_{tag}"]["pre_F_p"] = F, p

firm = df.groupby("gvkey").first()
out["exposure"] = {"firms": int(len(firm)), "sd": float(firm.chatterji_chatgpt_usage.std()),
                   "min": float(firm.chatterji_chatgpt_usage.min()), "max": float(firm.chatterji_chatgpt_usage.max()),
                   "sd_elo": float(firm.eloundou_exposure.std())}
d21 = df[(df.year == 2021) & df.industry_2digit.notna()].copy()
d21["resid"] = d21.chatterji_chatgpt_usage - d21.groupby("industry_2digit").chatterji_chatgpt_usage.transform("mean")
out["resid"] = {"firms": int(len(d21)), "sd": float(d21.resid.std()), "sd_raw": float(d21.chatterji_chatgpt_usage.std()),
                "share_var_industry": float(1 - d21.resid.var() / d21.chatterji_chatgpt_usage.var()),
                "share_within_04": float((d21.resid.abs() <= 0.04).mean()),
                "min": float(d21.resid.min()), "max": float(d21.resid.max())}
d21[["gvkey", "resid"]].to_csv(DATA / "resid_2021.csv", index=False)
q = firm.chatterji_chatgpt_usage.quantile([1 / 3, 2 / 3])
df["tercile"] = df.gvkey.map(pd.cut(firm.chatterji_chatgpt_usage, [-1, q.iloc[0], q.iloc[1], 2], labels=["low", "mid", "high"]))
trend = df[df.tercile.isin(["low", "high"])].groupby(["tercile", "year"], observed=True)[["roa", "revenue_growth"]].mean()
out["terciles"] = {f"{t}_{y}": {"roa": float(r.roa), "growth": float(r.revenue_growth) if pd.notna(r.revenue_growth) else None}
                   for (t, y), r in trend.iterrows()}
json.dump(out, open(ROOT / "results" / "results.json", "w"), indent=1)
print("saved results/results.json")
