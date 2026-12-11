"""
QAQC check C14 - independent re-parse of every transcribed table.

C02 only proves that a number occurs somewhere on its cited page. This check is
stricter: for each data table it rebuilds the sequence of values in the order the
PDF text layer prints them (row/column order specific to each table, including
the interleaved columns of Sarkar Tables 2, 7, 8) from the *verified records*,
then requires that sequence to appear as an ordered subsequence of the numeric
tokens of the PDF page, with at most MAX_SKIP unrelated tokens between
consecutive values (unrelated tokens = SEs, S.E.M., D.F., significance letters,
axis labels...). A transposed, shifted or mistyped value breaks the chain.

Usable as a module (qaqc.py calls run()) or standalone:
    python pipeline/verify_tables.py
"""
import re
import sys
from pathlib import Path

import fitz
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PAPERS_DIR, VERIFIED_CSV, FIGURES_CSV  # noqa: E402

MAX_SKIP = 6
NUM = re.compile(r"\d[\d,]*\.?\d*")


def page_numbers(paper, page):
    doc = fitz.open(PAPERS_DIR / f"{paper}.pdf")
    toks = []
    words = [w[4] for w in doc[page - 1].get_text("words")]
    # re-join numbers typeset with a stray space after the decimal point (Ghosh Table 2 prints '52. 4', '43. 7')
    merged, i = [], 0
    while i < len(words):
        if re.fullmatch(r"\d+\.", words[i]) and i + 1 < len(words) and re.fullmatch(r"\d+", words[i + 1]):
            merged.append(words[i] + words[i + 1]); i += 2
        else:
            merged.append(words[i]); i += 1
    for w in merged:
        for m in NUM.finditer(w):
            s = m.group().replace(",", "").rstrip(".")
            try:
                toks.append(float(s))
            except ValueError:
                pass
    return toks


def chain(expected, toks, max_skip=MAX_SKIP):
    """Ordered match allowing <= MAX_SKIP skipped tokens between consecutive hits."""
    pos, n_ok, worst, first_fail = -1, 0, 0, None
    for i, v in enumerate(expected):
        lo = pos + 1
        hi = len(toks) if pos < 0 else min(len(toks), pos + 2 + max_skip)
        hit = next((j for j in range(lo, hi) if abs(toks[j] - v) < 1e-9), None)
        if hit is None:
            first_fail = (i, v)
            break
        if pos >= 0:
            worst = max(worst, hit - pos - 1)
        pos = hit
        n_ok += 1
    return n_ok, worst, first_fail


def V(d, **kw):
    s = d
    for k, v in kw.items():
        if k == "treatment_startswith":
            s = s[s.treatment.str.startswith(v)]
        else:
            s = s[s[k] == v]
    if len(s) != 1:
        raise ValueError(f"{kw}: {len(s)} records")
    return s.iloc[0]


def sequences(d):
    """Yield (paper, page, table_name, [(record_id, value), ...]) in printed order."""
    P = d[d.paper == "Pandey_2012"]
    seq = []
    for var in ["pH", "bulk_density", "SOC", "total_N", "available_P", "sand", "silt", "clay"]:
        r = V(P, variable=var, year="2003", category="soil_initial")
        seq.append((r.record_id, float(r.value)))
        if r.se:
            seq.append((r.record_id + "(se)", float(r.se)))
        for t in ["RCT-WCT", "RNT-WCT", "RCT-WNT", "RNT-WNT"]:
            r = V(P, variable=var, year="2009", treatment=t)
            seq.append((r.record_id, float(r.value)))
            if r.se:
                seq.append((r.record_id + "(se)", float(r.se)))
    yield "Pandey_2012", 3, "Table 1", seq

    G = d[d.paper == "Ghosh_2017"]
    for site, page, name, rots in [("IIPR_Kanpur_Lowland", 5, "Table 3", ["RW", "RWRC"]),
                                    ("IIPR_Kanpur_Upland", 6, "Table 4", ["MW", "MWMC"])]:
        seq = []
        for depth in ["0", "20", "40"]:
            for t in rots + ["CT", "RDF", "ORG"]:
                for var in ["Cfrac1_very_labile", "Cfrac2_labile", "Cfrac3_less_labile", "Cfrac4_non_labile", "TOC"]:
                    r = V(G, site=site, variable=var, depth_top_cm=depth, treatment=f"{t} [marginal mean]")
                    seq.append((r.record_id, float(r.value)))
        yield "Ghosh_2017", page, name, seq
    seq = []
    for site, rots in [("IIPR_Kanpur_Lowland", ["RW", "RWRC"]), ("IIPR_Kanpur_Upland", ["MW", "MWMC"])]:
        for rot in rots:
            for nm in ["RDF", "ORG"]:
                for var in ["annual_N_input", "annual_P_input", "annual_K_input", "annual_S_input", "annual_Zn_input",
                            "cumulative_C_input_FYM", "cumulative_C_input_residue", "cumulative_C_input_total"]:
                    s = G[(G.site == site) & (G.variable == var) & (G.treatment == f"{rot}-{nm}")]
                    if len(s):
                        seq.append((s.record_id.iloc[0], float(s.value.iloc[0])))
    yield "Ghosh_2017", 4, "Table 2", seq
    seq = []
    for site, crops in [("IIPR_Kanpur_Lowland", ["rice", "wheat", "chickpea"]), ("IIPR_Kanpur_Upland", ["maize", "wheat", "chickpea"])]:
        for c in crops:
            for var in ["N_rate_total", "P_rate_total", "K_rate_total"]:
                r = V(G, site=site, crop=c, variable=var)
                seq.append((r.record_id, float(r.value)))
    yield "Ghosh_2017", 3, "Table 1 (N-P-K)", seq, 20  # cultivar names, spacing, weeks, DAS between rates

    S = d[d.paper == "Sarkar_2011"]
    seq = []
    for var in ["pH", "SOC", "clay", "silt", "sand", "bulk_density", "Ksat"]:
        for dt in ["0", "15", "30"]:
            r = V(S, category="soil_initial", variable=var, depth_top_cm=dt)
            seq.append((r.record_id, float(r.value)))
    yield "Sarkar_2011", 5, "Table 1 (pH..Ksat)", seq
    seq = []
    for var in ["CEC", "total_N"]:
        for dt in ["0", "15", "30"]:
            r = V(S, category="soil_initial", variable=var, depth_top_cm=dt)
            seq.append((r.record_id, float(r.value)))
    yield "Sarkar_2011", 5, "Table 1 (CEC, TN)", seq
    seq = []
    for a, b in [("T1", "T3"), ("T2", "T4"), ("r0w0", "r0w0"), ("r0w1", "r0w1"), ("r1w0", "r1w0"), ("r1w1", "r1w1"),
                 ("N0", "N0"), ("N40", "N40"), ("N60", "N60"), ("N80", "N80"), ("N100", "N100"), ("N120", "N120")]:
        for sysn, t in [("TR-W-F", a), ("DR-W-F", b)]:
            r = V(S, variable="SOC", category="soil_end", treatment=f"{sysn}:{t} [marginal mean]")
            seq.append((r.record_id, float(r.value)))
    yield "Sarkar_2011", 10, "Table 2 (TWF/DWF interleaved)", seq
    for sysn, page, name, tills in [("TR-W-F", 14, "Table 3", ["T1", "T2"]), ("DR-W-F", 15, "Table 4", ["T3", "T4"])]:
        seq = []
        for t in tills:
            for res in ["r0w0", "r0w1", "r1w0", "r1w1"]:
                for dt in ["0", "15", "30"]:
                    for var in ["bulk_density", "Ksat"]:
                        r = V(S, variable=var, category="soil_end", depth_top_cm=dt, treatment=f"{sysn}:{t}x{res} [mean over N]")
                        seq.append((r.record_id, float(r.value)))
        yield "Sarkar_2011", page, name, seq
    seq = []
    for wt in ["t0", "t1"]:
        for res in ["r0w0", "r0w1", "r1w0", "r1w1"]:
            for dt in ["0", "15", "30"]:
                for var, sysn in [("bulk_density", "TR-W-F"), ("bulk_density", "DR-W-F"), ("Ksat", "TR-W-F"), ("Ksat", "DR-W-F")]:
                    r = V(S, variable=var, category="soil_intermediate", depth_top_cm=dt,
                          treatment=f"{sysn}:wheat {wt}x{res} [mean over rice tillage & N]")
                    seq.append((r.record_id, float(r.value)))
    yield "Sarkar_2011", 16, "Table 5", seq
    for sysn, name, levels in [("TR-W-F", "Table 6A", ["T1", "T2", "r0w0", "r0w1", "r1w0", "r1w1"]),
                               ("DR-W-F", "Table 6B", ["T3", "T4", "r0w0", "r0w1", "r1w0", "r1w1"])]:
        seq = []
        for lv in levels:
            for yr in ["2001", "2002", "2003"]:
                s = S[(S.variable == "grain_yield") & (S.crop == "rice") & (S.year == yr) & (S.treatment == f"{sysn}:{lv} [marginal mean]")]
                if len(s):
                    seq.append((s.record_id.iloc[0], float(s.value.iloc[0])))
        yield "Sarkar_2011", 22, name, seq, 10  # S.E.M. + D.F. row and r0w0 digits between blocks
    for sysn, page, name, tills in [("TR-W-F", 23, "Table 7", ["T1", "T2"]), ("DR-W-F", 24, "Table 8", ["T3", "T4"])]:
        seq = []
        for t in tills:
            for wt in ["t0", "t1"]:
                for yr in ["2001-02", "2002-03"]:
                    r = V(S, variable="grain_yield", crop="wheat", year=yr, treatment=f"{sysn}:{t}x{wt} [marginal mean]")
                    seq.append((r.record_id, float(r.value)))
        for lv, yr in [("r0", "2001-02"), ("r0w0", "2002-03"), ("r0w1", "2002-03"), ("r1", "2001-02"), ("r1w0", "2002-03"), ("r1w1", "2002-03")]:
            r = V(S, variable="grain_yield", crop="wheat", year=yr, treatment=f"{sysn}:{lv} [marginal mean]")
            seq.append((r.record_id, float(r.value)))
        yield "Sarkar_2011", page, name, seq


def run(d=None):
    if d is None:
        parts = [pd.read_csv(VERIFIED_CSV, dtype=str)]
        if FIGURES_CSV.exists():  # figure values are not table values; optional here
            parts.append(pd.read_csv(FIGURES_CSV, dtype=str))
        d = pd.concat(parts).fillna("")
    out = []
    for item in sequences(d):
        paper, page, name, seq = item[:4]
        skip = item[4] if len(item) > 4 else MAX_SKIP
        toks = page_numbers(paper, page)
        n_ok, worst, fail = chain([v for _, v in seq], toks, skip)
        n_values = sum(1 for rid, _ in seq if not rid.endswith("(se)"))
        out.append(dict(paper=paper, page=page, table=name, n_expected=len(seq), n_values=n_values, n_matched=n_ok,
                        max_skip=worst, skip_allowed=skip, ok=n_ok == len(seq),
                        first_failure="" if fail is None else f"#{fail[0]} {seq[fail[0]][0]} = {fail[1]}",
                        record_ids=[rid for rid, _ in seq if not rid.endswith("(se)")]))
    return out


if __name__ == "__main__":
    tot = 0
    for r in run():
        tot += r["n_values"]
        print(f"{'OK  ' if r['ok'] else 'FAIL'} {r['paper']:<12} p.{r['page']:<3} {r['table']:<30} "
              f"{r['n_matched']}/{r['n_expected']} matched in order (max skip {r['max_skip']}) {r['first_failure']}")
    print("table values covered:", tot)
