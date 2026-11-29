"""Readable CSV tables from results/results.json (and the original-pipeline results).

Usage: python analysis/make_tables.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
fixed = json.load(open(RESULTS / "results.json"))
orig = json.load(open(RESULTS / "results_original_pipeline.json"))
U, E = "chatterji_chatgpt_usage_x_post", "eloundou_exposure_x_post"

SPECS = [
    ("Firm + year FE", "fe", U), ("+ log assets", "assets", U), ("Firm + industry-by-year FE", "indyear", U),
    ("Firms observed before and after", "bal_fe", U), ("Total assets >= $10M", "big_fe", U),
    ("Total assets >= $10M, industry-by-year FE", "big_indyear", U),
    ("Eloundou index, firm + year FE", "elo_fe", E), ("Eloundou index, industry-by-year FE", "elo_indyear", E),
]
rows = []
for label, key, term in SPECS:
    for outcome in ("roa", "revenue_growth"):
        r = fixed[f"{outcome}_{key}"]
        rows.append({"specification": label, "outcome": outcome, "coef": r[term]["b"], "se": r[term]["se"],
                     "p": r[term]["p"], "observations": r["n"], "firms": r["firms"], "r2": r["r2"]})
pd.DataFrame(rows).to_csv(RESULTS / "did_estimates.csv", index=False, float_format="%.4f")

rows = []
for outcome in ("roa", "revenue_growth"):
    for tag, measure in (("es", "chatterji"), ("es_elo", "eloundou")):
        r = fixed[f"{outcome}_{tag}"]
        for k, v in r.items():
            if isinstance(v, dict):
                rows.append({"outcome": outcome, "measure": measure, "year": int(k[1:]), "coef": v["b"],
                             "se": v["se"], "p": v["p"]})
        rows.append({"outcome": outcome, "measure": measure, "year": "pre-trend F", "coef": r["pre_F"],
                     "se": None, "p": r["pre_F_p"]})
pd.DataFrame(rows).to_csv(RESULTS / "event_study.csv", index=False, float_format="%.4f")

rows = []
for label, key in (("Firm + year FE", "fe"), ("+ log assets", "assets"), ("Firm + industry-by-year FE", "indyear")):
    for outcome in ("roa", "revenue_growth"):
        o, f = orig[f"{outcome}_{key}"], fixed[f"{outcome}_{key}"]
        rows.append({"specification": label, "outcome": outcome,
                     "original_coef": o[U]["b"], "original_se": o[U]["se"], "original_firms": o["firms"],
                     "corrected_coef": f[U]["b"], "corrected_se": f[U]["se"], "corrected_firms": f["firms"]})
for outcome in ("roa", "revenue_growth"):
    rows.append({"specification": "Event study pre-trend F", "outcome": outcome,
                 "original_coef": orig[f"{outcome}_es"]["pre_F"], "corrected_coef": fixed[f"{outcome}_es"]["pre_F"]})
pd.DataFrame(rows).to_csv(RESULTS / "original_vs_corrected.csv", index=False, float_format="%.4f")
print("tables saved")
