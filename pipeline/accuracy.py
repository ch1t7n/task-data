"""
Step 5 - Quantify extraction accuracy.

A. Text-layer fidelity: share of verified numeric table/text values that appear
   verbatim on the cited page of the PDF text layer (what a text-only LLM sees).
B. Manual hand-check: a stratified random sample (seed 20261121) of numeric
   records is written to qaqc/manual_check_sample.csv. A reviewer compares each
   against the rendered PDF page and fills `check_result` (match / mismatch) and
   `correct_value`. If qaqc/manual_check_results.csv exists, the match rate and
   a 95 % Wilson confidence interval are computed.
C. LLM run vs verified: if extraction/llm_raw/<paper>.json exists (output of
   pipeline/extract_llm.py), LLM records are matched to verified records on
   (variable, treatment code, depth, year, crop) and precision / recall / value
   accuracy are reported.

Output: qaqc/accuracy_report.json (+ printed summary)
"""
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import LLM_RAW, PAPERS, QAQC_DIR  # noqa: E402

SEED = 20261121
N_PER_PAPER = 20


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round(c - h, 4), round(c + h, 4)


def fidelity():
    lg = pd.read_csv(QAQC_DIR / "qaqc_log.csv").fillna("")
    out = {}
    for _, r in lg[(lg.check_id == "C02") & lg.scope.str.contains("numeric table/text records")].iterrows():
        m = re.match(r"(\d+) found \(([\d.]+)%\); (\d+) not found", r.observed)
        out[r.paper] = {"n": int(m.group(1)) + int(m.group(3)), "found": int(m.group(1)), "rate_pct": float(m.group(2))}
    return out


def sample():
    d = pd.read_csv(QAQC_DIR / "dataset_qaqc.csv", dtype=str).fillna("")
    d = d[(d.value != "") & (d.category != "qaqc_reference")]
    parts = []
    for p in PAPERS:
        g = d[d.paper == p]
        parts.append(g.sample(n=min(N_PER_PAPER, len(g)), random_state=SEED))
    s = pd.concat(parts)[["record_id", "paper", "page", "location", "category", "variable", "treatment", "crop", "year",
                          "depth_top_cm", "depth_bottom_cm", "value", "unit", "source_type"]]
    s = s.sort_values(["paper", "page", "record_id"])
    for c in ("check_result", "correct_value", "checked_against", "checker", "comment"):
        s[c] = ""
    path = QAQC_DIR / "manual_check_sample.csv"
    if not path.exists():
        s.to_csv(path, index=False)
    return path, len(s)


def manual_results():
    path = QAQC_DIR / "manual_check_results.csv"
    if not path.exists():
        return None
    r = pd.read_csv(path, dtype=str).fillna("")
    r = r[r.check_result != ""]
    k = int((r.check_result == "match").sum())
    n = len(r)
    by_paper = {p: {"n": int((g.check_result != "").sum()), "match": int((g.check_result == "match").sum())}
                for p, g in r.groupby("paper")}
    return {"n_checked": n, "n_match": k, "match_rate": round(k / n, 4) if n else None, "wilson95": wilson(k, n),
            "by_paper": by_paper, "mismatches": r[r.check_result != "match"].to_dict("records")}


def norm_trt(t):
    t = re.sub(r"\[.*?\]|\(.*?\)", "", str(t))
    return re.sub(r"\s+", "", t).upper()


def llm_vs_verified():
    out = {}
    d = pd.read_csv(QAQC_DIR / "dataset_qaqc.csv", dtype=str).fillna("")
    for p in PAPERS:
        f = LLM_RAW / f"{p}.json"
        if not f.exists():
            out[p] = "not run (no API credential in this environment)"
            continue
        recs = pd.DataFrame(json.loads(f.read_text())["parsed"]["records"]).fillna("")
        gold = d[(d.paper == p) & (d.value != "") & (d.category != "qaqc_reference")].copy()
        key = lambda df: (df.variable.str.lower() + "|" + df.treatment.map(norm_trt) + "|" +
                          df.depth_top_cm.astype(str).str.replace(".0", "", regex=False) + "|" + df.year.astype(str))
        gold["k"] = key(gold)
        recs = recs[recs.value != ""].copy()
        recs["k"] = key(recs)
        m = gold.merge(recs[["k", "value", "unit"]], on="k", how="left", suffixes=("", "_llm"))
        found = m.value_llm.notna() & (m.value_llm != "")
        def same(a, b):
            try:
                return abs(float(a) - float(b)) < 1e-9
            except ValueError:
                return False
        correct = [same(a, b) for a, b in zip(m.value, m.value_llm.fillna(""))]
        out[p] = {"gold_numeric": len(gold), "llm_numeric": len(recs), "matched_keys": int(found.sum()),
                  "recall": round(found.mean(), 4), "value_accuracy_on_matched": round(sum(correct) / max(found.sum(), 1), 4),
                  "llm_records_not_in_gold": int((~recs.k.isin(gold.k)).sum())}
    return out


def main():
    rep = {"A_text_layer_fidelity": fidelity()}
    path, n = sample()
    rep["B_manual_sample"] = {"file": str(path.relative_to(QAQC_DIR.parent)), "n_sampled": n, "seed": SEED}
    rep["B_manual_results"] = manual_results()
    rep["C_llm_vs_verified"] = llm_vs_verified()
    (QAQC_DIR / "accuracy_report.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "B_manual_results"}, indent=1))
    if rep["B_manual_results"]:
        mr = rep["B_manual_results"]
        print(f"Manual check: {mr['n_match']}/{mr['n_checked']} match = {mr['match_rate']}, Wilson 95% CI {mr['wilson95']}")


if __name__ == "__main__":
    main()
