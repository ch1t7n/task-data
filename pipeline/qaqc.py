"""
Step 4 - QAQC checks as code.

Input : extraction/verified/verified_records.csv + extraction/figures/figure_digitised.csv
Output: qaqc/qaqc_log.csv          one row per check x scope (PASS / FAIL / WARN / INFO / FIXED)
        qaqc/dataset_qaqc.csv      dataset + standardised values/units + per-record QAQC flags
        qaqc/derived_values.csv    values computed by QAQC (SOC stocks, elemental P/K, ...)

Every check states WHY it matters for DayCent (column `daycent_relevance`) and
what was done (`action`: auto_fixed | human_review | accepted_as_reported |
documented). Nothing in the source values is overwritten: fixes are applied to
the *_std columns only and each one is logged.
"""
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_CSV, INTERIM, QAQC_DIR, VERIFIED_CSV  # noqa: E402

LOG = []
FLAGS = {}          # record_id -> set(check ids)
REVIEW = set()      # record_ids needing human review
DERIVED = []


def log(check_id, name, relevance, paper, scope, status, observed="", expected="", action="", record_ids=()):
    LOG.append(dict(check_id=check_id, check_name=name, daycent_relevance=relevance, paper=paper, scope=scope,
                    status=status, observed=observed, expected=expected, action=action,
                    record_ids=";".join(record_ids)))
    if status in ("FAIL", "WARN", "FIXED"):
        for r in record_ids:
            FLAGS.setdefault(r, set()).add(f"{check_id}:{status}")
            if action.startswith("human_review"):
                REVIEW.add(r)


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
def load():
    v = pd.read_csv(VERIFIED_CSV, dtype=str).fillna("")
    f = pd.read_csv(FIGURES_CSV, dtype=str).fillna("")
    d = pd.concat([v, f], ignore_index=True)
    d["value_num"] = d["value"].map(num)
    d["dtop"] = d["depth_top_cm"].map(num)
    d["dbot"] = d["depth_bottom_cm"].map(num)
    return d


# --------------------------- C01 completeness ------------------------------
def c01(d):
    rel = "Every DayCent input must be traceable to a page/table for MRV audit."
    for paper, g in d.groupby("paper"):
        bad = g[(g.page == "") | (g.location == "") | (g.variable == "") |
                ((g.value == "") & (g.value_text == "") & (g.date == ""))]
        nounit = g[(g.value_num.notna()) & (g.unit == "")]
        ids = list(bad.record_id) + list(nounit.record_id)
        log("C01", "Record completeness (source, variable, value, unit present)", rel, paper,
            f"{len(g)} records", "PASS" if not ids else "FAIL",
            f"{len(ids)} incomplete records", "0", "documented" if not ids else "human_review", ids)


# --------------------------- C02 traceability ------------------------------
def page_texts():
    out = {}
    for p in ["Pandey_2012", "Ghosh_2017", "Sarkar_2011"]:
        pages = json.loads((INTERIM / p / "pages.json").read_text(encoding="utf-8"))
        out[p] = {pg["page"]: pg["text"] for pg in pages}
    return out


def value_pattern(v):
    """regex for a number as it may be printed (trailing zeros, thousands comma)."""
    if float(v).is_integer():
        i = int(float(v))
        s = f"{i:,}" if i >= 1000 else str(i)
        alts = {re.escape(s), re.escape(str(i)), re.escape(str(i)) + r"\.0+"}
        return r"(?<![\d.])(?:" + "|".join(alts) + r")(?![\d])"
    s = repr(float(v)).rstrip("0")
    return r"(?<![\d])" + re.escape(s) + r"0*(?![\d])"


def c02(d):
    rel = ("A value that cannot be found on its cited page is either mis-cited or mis-transcribed; "
           "it also shows where a text-layer-only LLM would fail (lost symbols, reflow).")
    texts = page_texts()
    for paper, g in d.groupby("paper"):
        cand = g[(g.value_num.notna()) & g.source_type.isin(["table", "text"])]
        found, missing = [], []
        for _, r in cand.iterrows():
            t = texts[paper].get(int(r.page), "")
            if re.search(value_pattern(r.value_num), t):
                found.append(r.record_id)
            else:
                missing.append(r)
        conv = [r for r in missing if "printed" in r.unit or "Converted" in r.note]
        conv_ids = {r.record_id for r in conv}
        derived = [r for r in missing if r.record_id not in conv_ids]
        log("C02", "Source traceability: number present on cited page (text layer)", rel, paper,
            f"{len(cand)} numeric table/text records", "PASS" if not missing else "WARN",
            f"{len(found)} found ({100 * len(found) / max(len(cand), 1):.1f}%); {len(missing)} not found",
            "100%", "documented", [])
        if conv:
            log("C02", "Source traceability: coordinate converted from deg-min", rel, paper,
                ", ".join(f"{r.variable}={r.value}" for r in conv), "FIXED",
                "text layer lost ° and ′ (e.g. '26270N')", "decimal degrees",
                "auto_fixed (converted during verification; original string kept in unit)", [r.record_id for r in conv])
        for r in derived:
            log("C02", "Source traceability: number not on cited page", rel, paper,
                f"{r.record_id} {r.variable}={r.value} {r.unit} (p.{r.page})", "WARN",
                "not found verbatim", "found",
                "accepted_as_reported (arithmetic stated in text)" if "split" in r.note or "two equal" in r.note
                else "human_review", [r.record_id])


# --------------------------- C03 units --------------------------------------
UNIT_STD = {  # (variable, printed unit) -> (std unit, factor, fix description or "")
    ("bulk_density", "g/cm3"): ("g cm-3", 1, ""),
    ("bulk_density", "Mg/m3"): ("g cm-3", 1, ""),
    ("bulk_density", "Mg/m"): ("g cm-3", 1, "unit printed 'Mg/m' (missing superscript 3) -> Mg m-3"),
    ("SOC", "%"): ("g kg-1", 10, ""),
    ("SOC", "g/kg"): ("g kg-1", 1, ""),
    ("total_N", "mg/g"): ("g kg-1", 1, ""),
    ("total_N", "g/kg"): ("g kg-1", 1, ""),
    ("available_P", "ug/g"): ("mg kg-1", 1, "text layer reads 'mg/g'; rendered page shows 'µg/g' (µ glyph lost)"),
    ("Ksat", "cm/day"): ("cm d-1", 1, ""),
    ("sand", "%"): ("%", 1, ""), ("silt", "%"): ("%", 1, ""), ("clay", "%"): ("%", 1, ""),
    ("grain_yield", "kg/ha"): ("kg ha-1", 1, ""),
    ("pH", "-"): ("-", 1, ""),
}


def c03(d):
    rel = "DayCent files require fixed units (BD g cm-3, fractions 0-1, Ksat cm s-1, fert g m-2); mixing units corrupts runs."
    d["value_std"] = None
    d["unit_std"] = ""
    for i, r in d.iterrows():
        key = (r.variable, r.unit)
        if key in UNIT_STD and r.value_num is not None:
            u, f, _ = UNIT_STD[key]
            d.at[i, "value_std"] = round(r.value_num * f, 6)
            d.at[i, "unit_std"] = u
    for (var, unit), (u, f, fix) in UNIT_STD.items():
        sel = d[(d.variable == var) & (d.unit == unit)]
        if sel.empty:
            continue
        for paper, g in sel.groupby("paper"):
            if fix:
                log("C03", "Unit normalisation (fix)", rel, paper, f"{var} [{unit}] -> [{u}] x{f}", "FIXED",
                    fix, u, "auto_fixed", list(g.record_id))
            else:
                log("C03", "Unit normalisation", rel, paper, f"{var} [{unit}] -> [{u}] x{f} ({len(g)} values)",
                    "PASS", unit, u, "auto_fixed" if f != 1 else "documented")
    # mixed units of the same variable within one paper
    for (paper, var), g in d[d.value_num.notna()].groupby(["paper", "variable"]):
        units = sorted(set(g.unit))
        if len(units) > 1 and var not in ("N_application",):
            std = set(g.unit_std) - {""}
            log("C03", "Mixed units within paper", rel, paper, var, "PASS" if len(std) == 1 else "WARN",
                ", ".join(units), "one standard unit", "auto_fixed" if len(std) == 1 else "human_review",
                [] if len(std) == 1 else list(g.record_id))
    ns = d[d.unit == "not stated"]
    for paper, g in ns.groupby("paper"):
        log("C03", "Unit not stated in source", rel, paper, f"{len(g)} values ({', '.join(sorted(set(g.variable)))})",
            "FAIL", "no unit row in Tables 3-4", "explicit unit",
            "human_review (unit inferred as Mg C/ha per layer by C10/C13 but NOT converted)", list(g.record_id))


# --------------------------- C04 plausible ranges ----------------------------
RANGES = {  # variable: (lo, hi, unit_std, warn_hi or None)
    "bulk_density": (0.9, 1.85, "g cm-3"),
    "pH": (3.5, 9.5, "-"),
    "SOC": (0.5, 60, "g kg-1"),
    "total_N": (0.1, 5.0, "g kg-1"),
    "sand": (0, 100, "%"), "silt": (0, 100, "%"), "clay": (0, 100, "%"),
    "Ksat": (0.01, 1000, "cm d-1"),
}
YIELD = {"rice": (500, 10000), "wheat": (500, 8000)}


def c04(d):
    rel = "Out-of-range inputs (e.g. BD > 2) make DayCent water/porosity calculations physically impossible."
    for var, (lo, hi, u) in RANGES.items():
        sel = d[(d.variable == var) & d.value_std.notna()]
        for paper, g in sel.groupby("paper"):
            bad = g[(g.value_std.astype(float) < lo) | (g.value_std.astype(float) > hi)]
            log("C04", f"Plausible range: {var}", rel, paper, f"{len(g)} values, range [{lo}, {hi}] {u}",
                "PASS" if bad.empty else "FAIL",
                "; ".join(f"{r.treatment} {r.depth_top_cm}-{r.depth_bottom_cm}cm={r.value_std}" for _, r in bad.iterrows()) or
                f"min {g.value_std.astype(float).min()}, max {g.value_std.astype(float).max()}",
                f"{lo}-{hi}", "human_review (value kept as printed, withheld from DayCent draft)" if not bad.empty else "documented",
                list(bad.record_id))
    sel = d[(d.variable == "grain_yield") & d.value_num.notna()]
    for (paper, crop), g in sel.groupby(["paper", "crop"]):
        lo, hi = YIELD[crop]
        bad = g[(g.value_num < lo) | (g.value_num > hi)]
        log("C04", f"Plausible range: {crop} grain yield", rel, paper, f"{len(g)} values [{lo}, {hi}] kg/ha",
            "PASS" if bad.empty else "FAIL", f"min {g.value_num.min():.0f}, max {g.value_num.max():.0f}",
            f"{lo}-{hi}", "documented" if bad.empty else "human_review", list(bad.record_id))
    # coordinates within India
    for paper, g in d[d.variable.isin(["latitude", "longitude"])].groupby("paper"):
        ok = all((6 <= r.value_num <= 37) if r.variable == "latitude" else (68 <= r.value_num <= 98) for _, r in g.iterrows())
        log("C04", "Plausible range: coordinates within India", rel, paper, f"{len(g)} values",
            "PASS" if ok else "FAIL", ", ".join(f"{r.variable}={r.value}" for _, r in g.iterrows()), "lat 6-37 N, lon 68-98 E",
            "documented")
    # tillage depth
    for _, r in d[d.variable == "tillage_depth"].iterrows():
        st = "WARN" if r.value_num > 25 else "PASS"
        log("C04", "Plausible range: tillage depth", rel, r.paper, f"{r.treatment} {r.crop} = {r.value} cm", st,
            r.value, "<= 25 cm for harrow/cultivator", "human_review" if st == "WARN" else "documented",
            [r.record_id] if st == "WARN" else [])


# --------------------------- C05 depth layers --------------------------------
def c05(d):
    rel = "DayCent soils.in layers must be contiguous, non-overlapping and start at 0 cm."
    sel = d[d.dtop.notna() & d.dbot.notna() & d.category.isin(["soil_initial", "soil_end", "soil_intermediate"])
            & d.value_num.notna()]
    n_ok, problems = 0, []
    for key, g in sel.groupby(["paper", "site", "category", "treatment", "variable", "year"]):
        layers = sorted(set(zip(g.dtop, g.dbot)))
        errs = []
        if any(t >= b for t, b in layers):
            errs.append("top >= bottom")
        for (t1, b1), (t2, b2) in zip(layers, layers[1:]):
            if t2 < b1:
                errs.append(f"overlap {t1}-{b1} / {t2}-{b2}")
            elif t2 > b1:
                errs.append(f"gap {b1}-{t2}")
        if layers[0][0] != 0:
            errs.append(f"first layer starts at {layers[0][0]}")
        if errs:
            problems.append((key, errs, list(g.record_id)))
        else:
            n_ok += 1
    for paper in sorted(set(sel.paper)):
        pp = [p for p in problems if p[0][0] == paper]
        log("C05", "Depth layers contiguous / non-overlapping / start at 0", rel, paper,
            f"{n_ok + len(pp)} layer sets checked", "PASS" if not pp else "FAIL", f"{len(pp)} problem sets", "0",
            "documented" if not pp else "human_review", [i for p in pp for i in p[2]])
    log("C05", "Depth: 0.6-0.8 m layer sampled but not reported", rel, "Ghosh_2017", "Tables 3-4",
        "WARN", "layers 0-20, 20-40, 40-60 cm reported; 60-80 cm sampled (methods)", "all sampled layers",
        "documented (profile truncated at 60 cm)")
    log("C05", "Depth: methods typo '150-30 cm'", rel, "Sarkar_2011", "p.267 Soil Organic Carbon", "FIXED",
        "'0-15, 150-30, and 30-45 cm'", "15-30 cm (consistent with Tables 1, 3-5)", "auto_fixed (read as 15-30)")
    sar = d[(d.paper == "Sarkar_2011") & (d.variable == "SOC") & (d.category == "soil_end")]
    log("C05", "Depth of end-of-experiment SOC not stated", rel, "Sarkar_2011", "Table 2", "FAIL",
        "no depth given; 3 layers were sampled", "depth stated", "human_review (not assigned to a layer)",
        list(sar.record_id))
    gi = d[(d.paper == "Ghosh_2017") & (d.variable == "SOC") & (d.category == "soil_initial")]
    log("C05", "Depth of initial SOC not stated", rel, "Ghosh_2017", "p.430", "FAIL", "2.8 g/kg, no depth/method",
        "depth stated", "human_review", list(gi.record_id))
    pi = d[(d.paper == "Pandey_2012") & (d.category == "soil_initial") & d.value_num.notna()]
    log("C05", "Depth of 2003 baseline assumed", rel, "Pandey_2012", "Table 1 (2003)", "WARN",
        "Table 1 gives no depth; Sect 2.5 describes 0-15 cm sampling", "depth stated",
        "documented (assumption A-P1: 0-15 cm)", list(pi.record_id))


# --------------------------- C06/C07 texture ---------------------------------
def usda_class(sand, silt, clay):
    if silt + 1.5 * clay < 15: return "sand"
    if silt + 1.5 * clay < 30: return "loamy sand"
    if (7 <= clay < 20 and sand > 52 and silt + 2 * clay >= 30) or (clay < 7 and silt < 50 and silt + 2 * clay >= 30):
        return "sandy loam"
    if 7 <= clay < 27 and 28 <= silt < 50 and sand <= 52: return "loam"
    if (silt >= 50 and 12 <= clay < 27) or (50 <= silt < 80 and clay < 12): return "silt loam"
    if silt >= 80 and clay < 12: return "silt"
    if 20 <= clay < 35 and silt < 28 and sand > 45: return "sandy clay loam"
    if 27 <= clay < 40 and 20 < sand <= 45: return "clay loam"
    if 27 <= clay < 40 and sand <= 20: return "silty clay loam"
    if clay >= 35 and sand > 45: return "sandy clay"
    if clay >= 40 and silt >= 40: return "silty clay"
    return "clay"


def c06_c07(d):
    rel6 = "DayCent uses sand/clay fractions directly (water retention, decomposition); they must close to 100%."
    rel7 = "Reported texture class should agree with measured fractions; a mismatch signals a transcription or method problem."
    tex = d[d.variable.isin(["sand", "silt", "clay"]) & d.value_num.notna()]
    for key, g in tex.groupby(["paper", "treatment", "year", "depth_top_cm", "depth_bottom_cm"]):
        vals = dict(zip(g.variable, g.value_num))
        if len(vals) < 3:
            continue
        s = sum(vals.values())
        ok = abs(s - 100) <= 2
        log("C06", "Sand + silt + clay = 100 ± 2 %", rel6, key[0], f"{key[1]} {key[2]} {key[3]}-{key[4]} cm",
            "PASS" if ok else "FAIL", f"{s:.2f}", "100 ± 2", "documented" if ok else "human_review",
            [] if ok else list(g.record_id))
        cls = usda_class(vals["sand"], vals["silt"], vals["clay"])
        rep = d[(d.paper == key[0]) & (d.variable == "texture_class") & (d.treatment == key[1]) &
                (d.year == key[2]) & (d.depth_top_cm == key[3])]
        rep_cls = rep.value_text.iloc[0].lower() if len(rep) else "(site-level: sandy loam)"
        match = cls in rep_cls
        log("C07", "Texture class (USDA triangle) vs class printed", rel7, key[0],
            f"{key[1]} {key[2]} {key[3]}-{key[4]} cm", "PASS" if match else "WARN",
            f"fractions -> '{cls}'", f"paper: '{rep_cls}'",
            "documented" if match else "accepted_as_reported (fractions used for DayCent; class mismatch noted)",
            [] if match else list(g.record_id) + list(rep.record_id))


# --------------------------- C08 C:N ------------------------------------------
def c08(d):
    rel = "C:N controls DayCent SOM pool initialisation and N mineralisation; implausible C:N signals a unit error."
    soc = d[(d.variable == "SOC") & d.value_std.notna()]
    tn = d[(d.variable == "total_N") & d.value_std.notna()]
    for _, s in soc.iterrows():
        m = tn[(tn.paper == s.paper) & (tn.treatment == s.treatment) & (tn.year == s.year) &
               (tn.depth_top_cm == s.depth_top_cm)]
        if m.empty:
            continue
        n = m.iloc[0]
        cn = float(s.value_std) / float(n.value_std)
        ok = 6 <= cn <= 30
        log("C08", "C:N ratio plausibility (6-30)", rel, s.paper, f"{s.treatment} {s.year} {s.depth_top_cm}-{s.depth_bottom_cm} cm",
            "PASS" if ok else "FAIL", f"C:N = {cn:.1f}", "6-30",
            "documented" if ok else "human_review (TN unit probably % not g/kg; value not changed)",
            [] if ok else [s.record_id, n.record_id])


# --------------------------- C09 SOC stock -------------------------------------
def c09(d):
    rel = ("DayCent is initialised and evaluated on SOC stocks (g C m-2) = conc x BD x thickness; "
           "this ties concentration and bulk density together and exposes BD errors.")
    soc = d[(d.variable == "SOC") & d.value_std.notna()]
    bd = d[(d.variable == "bulk_density") & d.value_std.notna()]
    for _, s in soc.iterrows():
        m = bd[(bd.paper == s.paper) & (bd.treatment == s.treatment) & (bd.year == s.year) &
               (bd.depth_top_cm == s.depth_top_cm) & (bd.category == s.category)]
        if m.empty or s.dtop is None or s.dbot is None:
            continue
        b = m.iloc[0]
        thick = s.dbot - s.dtop
        stock = float(s.value_std) * float(b.value_std) * thick * 0.1       # Mg C/ha
        bad_bd = not (0.9 <= float(b.value_std) <= 1.85)
        DERIVED.append(dict(paper=s.paper, site=s.site, category=s.category, treatment=s.treatment, year=s.year,
                            depth_top_cm=s.depth_top_cm, depth_bottom_cm=s.depth_bottom_cm,
                            variable="SOC_stock_derived", value=round(stock, 2), unit="Mg C/ha",
                            formula=f"SOC {s.value_std} g/kg x BD {b.value_std} g/cm3 x {thick:.0f} cm x 0.1",
                            inputs=f"{s.record_id};{b.record_id}",
                            status="UNRELIABLE (BD fails C04)" if bad_bd else "ok"))
        log("C09", "SOC stock = conc x BD x depth (derived; no paper reports both)", rel, s.paper,
            f"{s.treatment} {s.year} {s.depth_top_cm}-{s.depth_bottom_cm} cm",
            "FAIL" if bad_bd else "PASS", f"{stock:.2f} Mg C/ha", "BD in plausible range",
            "human_review" if bad_bd else "documented", [s.record_id, b.record_id] if bad_bd else [])
    log("C09", "Stock/concentration consistency not testable", rel, "Ghosh_2017", "Tables 3-4, Fig. 2", "WARN",
        "pools in Mg C/ha but no BD and no concentrations reported", "BD + concentration",
        "documented (cannot convert to concentration for DayCent)")
    log("C09", "Stock not derivable for end SOC", rel, "Sarkar_2011", "Table 2 vs Tables 3-4", "WARN",
        "end SOC depth unknown and SOC is marginal over tillage/residue/N while BD is per tillage x residue",
        "matching depth & treatment", "documented")


# --------------------------- C10 Ghosh fractions & unit evidence ---------------
def c10(d):
    rel = "Determines whether Ghosh TOC values are concentrations or stocks - a factor ~30 difference in DayCent initialisation."
    g = d[(d.paper == "Ghosh_2017") & (d.category == "soil_end") & d.value_num.notna()]
    fig = d[(d.paper == "Ghosh_2017") & (d.category == "qaqc_reference")]
    n_sum_ok, sum_bad, n_fig_ok, fig_bad = 0, [], 0, []
    for key, grp in g.groupby(["site", "treatment", "depth_top_cm"]):
        v = dict(zip(grp.variable, grp.value_num))
        ids = dict(zip(grp.variable, grp.record_id))
        s = v["Cfrac1_very_labile"] + v["Cfrac2_labile"] + v["Cfrac3_less_labile"] + v["Cfrac4_non_labile"]
        if abs(s - v["TOC"]) <= 0.03:
            n_sum_ok += 1
        else:
            sum_bad.append((key, s, v["TOC"], list(ids.values())))
        for pool, parts in [("active", ("Cfrac1_very_labile", "Cfrac2_labile")), ("passive", ("Cfrac3_less_labile", "Cfrac4_non_labile"))]:
            f = fig[(fig.site == key[0]) & (fig.treatment == key[1]) & (fig.depth_top_cm == key[2]) &
                    (fig.variable == f"{pool}_C_pool_fig2")]
            if f.empty:
                continue
            tv = v[parts[0]] + v[parts[1]]
            fv = f.value_num.iloc[0]
            if abs(tv - fv) <= 0.10:
                n_fig_ok += 1
            else:
                fig_bad.append((key, pool, tv, fv))
    log("C10", "C fractions sum to TOC (Cfrac1+2+3+4 = TOC, ±0.03)", rel, "Ghosh_2017", f"{n_sum_ok + len(sum_bad)} rows",
        "PASS" if not sum_bad else "FAIL",
        f"{n_sum_ok} ok; " + "; ".join(f"{k}: sum {s:.2f} vs TOC {t}" for k, s, t, _ in sum_bad), "all rows",
        "documented" if not sum_bad else "human_review", [i for *_, ids in sum_bad for i in ids])
    log("C10", "Table 3/4 pools equal Fig. 2 pools in Mg C/ha (±0.10)", rel, "Ghosh_2017",
        f"{n_fig_ok + len(fig_bad)} pool comparisons", "PASS" if not fig_bad else "WARN",
        f"{n_fig_ok} agree; " + "; ".join(f"{k} {p}: table {t:.2f} vs fig {f:.2f}" for k, p, t, f in fig_bad),
        "agreement => table unit is Mg C/ha per 20-cm layer",
        "documented: supports unit = Mg C/ha (still human_review, see C03)")


# --------------------------- C11 treatments ------------------------------------
DECLARED = {
    "Pandey_2012": {"RCT-WCT", "RCT-WNT", "RNT-WCT", "RNT-WNT", "Baseline_2003"},
    "Ghosh_2017": {"RW", "RWRC", "MW", "MWMC", "CT", "RDF", "ORG", "Baseline_2003"},
    "Sarkar_2011": {"TR-W-F", "DR-W-F", "T1", "T2", "T3", "T4", "t0", "t1", "r0w0", "r0w1", "r1w0", "r1w1",
                    "r0", "r1", "N0", "N40", "N60", "N80", "N100", "N120", "Baseline_2001"},
}
IGNORE = {"ALL", "marginal", "mean", "over", "N", "rice", "tillage", "wheat", "&", "x", "RDF", "treatments", "rates",
          "in", "Table", "1", "are", "the", "recommended", "dose", "phase", "no-till", "conventional-till", "RNT", "WNT",
          "RCT", "WCT", "T", "D", "(mean)", "T3 (mean)", "T4 (mean)"}


def c11(d):
    rel = "Treatment codes in tables must map to declared treatments so each DayCent schedule file gets the right inputs."
    for paper, g in d[d.category != "treatment"].groupby("paper"):
        undeclared = {}
        for _, r in g.iterrows():
            t = re.sub(r"\[.*?\]|\(.*?\)", " ", r.treatment)
            for tok in re.split(r"[;:\s]+|(?<=[0-9a-z])x(?=[A-Za-z])", t):
                tok = tok.strip()
                if not tok or tok in IGNORE:
                    continue
                parts = tok.split("-") if paper == "Ghosh_2017" and tok.count("-") == 1 else [tok]
                for p in parts:
                    if p not in DECLARED[paper] and p not in IGNORE and p not in ("TR-W-F", "DR-W-F"):
                        undeclared.setdefault(p, []).append(r.record_id)
        log("C11", "Treatments in tables match treatments declared in methods", rel, paper,
            f"{len(g)} records", "PASS" if not undeclared else "FAIL",
            ", ".join(f"{k} ({len(v)})" for k, v in undeclared.items()) or "all codes declared",
            "declared codes only", "documented" if not undeclared else "human_review",
            [i for v in undeclared.values() for i in v])
    # coverage: do full treatments have end-SOC values?
    cov = {
        "Pandey_2012": ("full", 4, 4),
        "Ghosh_2017": ("marginal_mean", 12, 0),
        "Sarkar_2011": ("marginal_mean", 2 * 2 * 2 * 4 * 6, 0),
    }
    for paper, (lvl, n_full, n_with) in cov.items():
        log("C11", "Full treatment combinations with end-of-experiment SOC", rel, paper,
            f"{n_full} full combinations", "PASS" if n_with == n_full else "WARN",
            f"{n_with} have SOC; data reported as {lvl}", "SOC for every simulated treatment",
            "documented (DayCent must be run per factor level / averaged scenario)")


# --------------------------- C12 cross-source claims ----------------------------
def c12(d):
    rel = "Numbers repeated in abstract/text/tables must agree; disagreements flag transcription or reporting errors."

    def V(paper, variable, treatment_like, depth=None, site=None, year=None, cat=None):
        s = d[(d.paper == paper) & (d.variable == variable) & d.treatment.str.startswith(treatment_like)]
        if depth is not None:
            s = s[s.depth_top_cm == str(depth)]
        if site:
            s = s[s.site == site]
        if year is not None:
            s = s[s.year == str(year)]
        if cat:
            s = s[s.category == cat]
        assert len(s) == 1, (paper, variable, treatment_like, depth, site, year, len(s))
        return s.value_num.iloc[0], s.record_id.iloc[0]

    def claim(paper, desc, computed, stated, tol, ids, src, fail_action="human_review"):
        ok = abs(computed - stated) <= tol
        log("C12", "Cross-source numeric claim", rel, paper, f"{desc} [{src}]", "PASS" if ok else "FAIL",
            f"computed {computed:.3f}", f"stated {stated}", "documented" if ok else fail_action, [] if ok else ids)

    L, U = "IIPR_Kanpur_Lowland", "IIPR_Kanpur_Upland"
    G = "Ghosh_2017"
    a, ia = V(G, "TOC", "RW ", 0, L); b, ib = V(G, "TOC", "RWRC", 0, L)
    claim(G, "TOC increase RW->RWRC 0-0.2 m (%)", (b / a - 1) * 100, 6.5, 0.06, [ia, ib], "abstract & p.433")
    a, ia = V(G, "TOC", "MW ", 0, U); b, ib = V(G, "TOC", "MWMC", 0, U)
    claim(G, "TOC increase MW->MWMC 0-0.2 m (%) - abstract", (b / a - 1) * 100, 13.4, 0.06, [ia, ib], "abstract",
          fail_action="documented (minor rounding inconsistency: abstract 13.4 vs text 13.5; table values unaffected)")
    claim(G, "TOC increase MW->MWMC 0-0.2 m (%) - results text", (b / a - 1) * 100, 13.5, 0.06, [ia, ib], "p.433")
    for t, st in [("MW ", 36.6), ("MWMC", 37.9)]:
        c, ic = V(G, "Cfrac1_very_labile", t, 0, U); toc, it = V(G, "TOC", t, 0, U)
        claim(G, f"Cfrac1 share of TOC upland {t.strip()} (%)", c / toc * 100, st, 0.06, [ic, it], "abstract")
    for t, st in [("RW ", 31.7), ("RWRC", 29.1)]:
        c, ic = V(G, "Cfrac3_less_labile", t, 0, L); toc, it = V(G, "TOC", t, 0, L)
        claim(G, f"Cfrac3 share of TOC lowland {t.strip()} (%)", c / toc * 100, st, 0.06, [ic, it], "abstract")

    def pool(site, t, depth, kind):
        p = ("Cfrac1_very_labile", "Cfrac2_labile") if kind == "active" else ("Cfrac3_less_labile", "Cfrac4_non_labile")
        x, i1 = V(G, p[0], t, depth, site); y, i2 = V(G, p[1], t, depth, site)
        return x + y, [i1, i2]
    for site, t, kind, st in [(L, "RWRC", "active", 1.15), (L, "RW ", "active", 0.94), (U, "MWMC", "active", 1.92),
                              (U, "MW ", "active", 1.62), (L, "RW ", "passive", 1.37), (L, "RWRC", "passive", 1.38),
                              (U, "MWMC", "passive", 1.21), (U, "MW ", "passive", 1.01),
                              (U, "ORG", "active", 1.95), (U, "RDF", "active", 1.78), (U, "CT", "active", 1.59),
                              (L, "ORG", "passive", 1.47), (L, "RDF", "passive", 1.36), (L, "CT", "passive", 1.32),
                              (U, "ORG", "passive", 1.16), (U, "RDF", "passive", 1.11), (U, "CT", "passive", 1.02)]:
        s0, i0 = pool(site, t, 0, kind); s1, i1 = pool(site, t, 20, kind)
        note = " (text does not say which system; matches upland)" if kind == "active" and t in ("ORG", "RDF", "CT") else ""
        claim(G, f"{kind} pool surface:subsurface ratio {site.split('_')[-1]} {t.strip()}{note}", s0 / s1, st, 0.01, i0 + i1, "p.437")
    # Table 1 vs Table 2 fertiliser arithmetic (RDF)
    for site, rot, crops in [(L, "RW", ["rice", "wheat"]), (L, "RWRC", ["rice", "wheat", "rice", "chickpea"]),
                             (U, "MW", ["maize", "wheat"]), (U, "MWMC", ["maize", "wheat", "maize", "chickpea"])]:
        yrs = len(crops) / 2
        rates = {}
        for var in ("N_rate_total", "P_rate_total", "K_rate_total"):
            tot, ids = 0, []
            for c in crops:
                s = d[(d.paper == G) & (d.site == site) & (d.variable == var) & (d.crop == c)]
                tot += s.value_num.iloc[0]; ids.append(s.record_id.iloc[0])
            rates[var] = (tot / yrs, ids)
        n2, inn = V(G, "annual_N_input", f"{rot}-RDF", site=site)
        p2, ip = V(G, "annual_P_input", f"{rot}-RDF", site=site)
        k2, ik = V(G, "annual_K_input", f"{rot}-RDF", site=site)
        claim(G, f"Annual N input {rot}-RDF: Table 1 rates vs Table 2", rates["N_rate_total"][0], n2, 0.5, rates["N_rate_total"][1] + [inn], "Tables 1-2")
        claim(G, f"Annual P input {rot}-RDF: Table 1 P2O5 x 0.4364 vs Table 2 P", rates["P_rate_total"][0] * 0.4364, p2, 0.5, rates["P_rate_total"][1] + [ip], "Tables 1-2")
        claim(G, f"Annual K input {rot}-RDF: Table 1 K2O x 0.8301 vs Table 2 K", rates["K_rate_total"][0] * 0.8301, k2, 0.5, rates["K_rate_total"][1] + [ik], "Tables 1-2")
    for site in (L, U):
        fc, ifc = V(G, "FYM_C_supplied", "ORG", site=site)
        for rot in (["RW", "RWRC"] if site == L else ["MW", "MWMC"]):
            cum, ic = V(G, "cumulative_C_input_FYM", f"{rot}-ORG", site=site)
            claim(G, f"FYM C: 448 kg C/yr x 8 yr vs Table 2 cumulative FYM C ({rot}-ORG, Mg C/ha)", fc * 8 / 1000, cum, 0.3, [ifc, ic], "p.431 vs Table 2")
    # LI claims (Table 5 not transcribed as DayCent input; values typed from Table 5 p.435)
    claim(G, "Lability index increase RW->RWRC 0-0.2 m (%) [Table 5: 1.28 -> 1.46]", (1.46 / 1.28 - 1) * 100, 14.1, 0.06, [], "p.437 vs Table 5")
    claim(G, "Mean LI lowland 0-0.2 m [Table 5 RW 1.28, RWRC 1.46]", (1.28 + 1.46) / 2, 1.37, 0.005, [], "p.437 vs Table 5")

    P_ = "Pandey_2012"
    n_basal = d[(d.paper == P_) & (d.variable == "N_application")].value_num.sum()
    claim(P_, "Sum of N splits (75 basal + 37.5 + 37.5) = total N", n_basal, 150, 0.01, [], "Sect 2.2")
    claim(P_, "15:15:15 complex: 75 kg N implies 75 kg P2O5 and K2O (full P, K dose)", 75 / 0.15 * 0.15, 75, 0.01, [], "Sect 2.2")
    y = {(r.treatment, int(r.year)): (r.value_num, r.record_id) for _, r in d[(d.paper == P_) & (d.variable == "grain_yield")].iterrows()}
    order09 = sorted(["RCT-WCT", "RNT-WCT", "RNT-WNT", "RCT-WNT"], key=lambda t: -y[(t, 2009)][0])
    ok09 = order09 == ["RCT-WCT", "RNT-WCT", "RNT-WNT", "RCT-WNT"]
    log("C12", "Cross-source claim (rank order)", rel, P_, "2009 yield order text 'RCT-WCT > RNT-WCT > RNT-WNT > RCT-WNT' vs Fig. 8 [p.142]",
        "PASS" if ok09 else "FAIL", " > ".join(order09), "text order", "documented")
    v = {t: y[(t, 2010)][0] for t in ["RCT-WCT", "RCT-WNT", "RNT-WCT", "RNT-WNT"]}
    ok10 = abs(v["RCT-WCT"] - v["RCT-WNT"]) / v["RCT-WCT"] < 0.1
    log("C12", "Cross-source claim (rank order)", rel, P_, "2010 yield text 'RCT-WCT ~ RCT-WNT > RNT-WCT ~ RNT-WNT' vs Fig. 8 [p.142]",
        "PASS" if ok10 else "FAIL", ", ".join(f"{k} {val:.0f}" for k, val in v.items()),
        "RCT-WCT ~ RCT-WNT", "human_review (text appears to swap RCT-WNT and RNT-WCT; figure values used)",
        [] if ok10 else [y[(t, 2010)][1] for t in v])
    inc = all(y[(t, 2010)][0] > y[(t, 2009)][0] for t in ["RCT-WCT", "RNT-WCT", "RCT-WNT"]) and y[("RNT-WNT", 2010)][0] <= y[("RNT-WNT", 2009)][0] * 1.0
    log("C12", "Cross-source claim", rel, P_, "'Yield higher in 2010 than 2009 except RNT-WNT' vs Fig. 8", "PASS" if inc else "FAIL",
        "consistent" if inc else "inconsistent", "text", "documented")
    log("C12", "Caption significance level", rel, P_, "Table 1 caption 'p < 0.5'", "WARN", "p < 0.5", "p < 0.05 (probable typo)",
        "documented (no effect on input values)")

    S_ = "Sarkar_2011"
    for yr, st in [(2001, 2), (2002, 5), (2003, 4)]:
        a, ia = V(S_, "grain_yield", "TR-W-F:T1 ", year=yr); b, ib = V(S_, "grain_yield", "TR-W-F:T2 ", year=yr)
        claim(S_, f"TR yield increase T1 vs T2 in {yr} (%, rounded)", round((a / b - 1) * 100), st, 0.0, [ia, ib], "p.283")
    for sysn, st in [("TR-W-F", 0.035), ("DR-W-F", 0.099)]:
        a, ia = V(S_, "SOC", f"{sysn}:r1w1"); b, ib = V(S_, "SOC", f"{sysn}:r0w0")
        claim(S_, f"SOC gain r1w1 over r0w0 {sysn} (% units)", (a - b) / 10, st, 0.0015, [ia, ib], "p.271",
              fail_action="documented (text 0.035% vs table 0.053%: probably transposed digits in text; DR claim matches exactly; table values kept)")
    for sysn, st in [("TR-W-F", 0.076), ("DR-W-F", 0.046)]:
        a, ia = V(S_, "SOC", f"{sysn}:N120"); b, ib = V(S_, "SOC", f"{sysn}:N0 ")
        claim(S_, f"SOC gain N120 over N0 {sysn} (% units)", (a - b) / 10, st, 0.0015, [ia, ib], "p.271")
    a, ia = V(S_, "SOC", "TR-W-F:T2"); b, ib = V(S_, "SOC", "TR-W-F:T1")
    claim(S_, "SOC decrease under T1 vs T2 'up to 0.05%' (% units)", (a - b) / 10, 0.05, 0.0015, [ia, ib], "p.269")

    def bdks(trt, depth, var):
        return V(S_, var, trt, depth=depth, cat="soil_end")
    for desc, trt, bd_st, ks_st in [("T1 (r0w0) 0-15 cm", "TR-W-F:T1xr0w0", 1.75, 7.81),
                                    ("T2 (r0w0) 0-15 cm", "TR-W-F:T2xr0w0", 1.73, 8.24),
                                    ("T1r1w1 0-15 cm", "TR-W-F:T1xr1w1", 1.68, 8.48),
                                    ("T2r1w1 0-15 cm", "TR-W-F:T2xr1w1", 1.69, 8.96)]:
        b, ib = bdks(trt, 0, "bulk_density"); k, ik = bdks(trt, 0, "Ksat")
        claim(S_, f"Text BD for {desc} vs Table 3", b, bd_st, 0.005, [ib], "p.274 text vs p.275 Table 3")
        claim(S_, f"Text Ksat for {desc} vs Table 3", k, ks_st, 0.005, [ik], "p.274-275 text vs Table 3")
    k, ik = bdks("DR-W-F:T4xr1w1", 0, "Ksat")
    claim(S_, "Text 'maximum Ksat 14.38 cm/day under T4r1w1' vs Table 4", k, 14.38, 0.005, [ik], "p.275 text vs p.276 Table 4")
    tab4max = d[(d.paper == S_) & (d.variable == "Ksat") & (d.location == "p.276 Table 4")].value_num.max()
    claim(S_, "Text maximum surface Ksat (14.38) vs maximum in Table 4", tab4max, 14.38, 0.005, [], "p.275 vs Table 4")
    log("C12", "Cross-source numeric claim", rel, S_, "Regression Fig. 4 intercept (N=0, r0w0) 0.3027 vs Table 2 TR N0 3.16 g/kg [p.272]",
        "WARN", "intercept 0.30 matches 3.0 g/kg only if equation is in %", "axis label 'g/kg'",
        "documented (Fig. 4-5 regression equations are in %, axis mislabelled)")
    log("C12", "Cross-source claim (units)", rel, S_, "Initial infiltration under wheat '56-65 mm/hr' vs 'maximum ... 7.0 mm/hr' [p.281]",
        "FAIL", "7.0 mm/hr < 56 mm/hr minimum", "consistent units (7.0 probably cm/hr per Fig. 10 axis)", "documented (not a DayCent input)")
    log("C12", "Cross-source claim (dates)", rel, S_, "Rice residue applied 'in November of 2002 and 2003' [p.270] vs Table 7 r1 effect in 2001-02",
        "WARN", "Table 7 shows rice-residue levels in 2001-02", "Nov 2001 and Nov 2002", "human_review (affects residue schedule)",
        list(d[(d.paper == S_) & (d.variable == "residue_rate") & (d.crop == "wheat")].record_id))
    log("C12", "Method description", rel, S_, "Infiltrometer 'outer 30 cm and inner 55 cm' [p.268]", "WARN",
        "inner ring larger than outer", "outer > inner (diameters swapped)", "documented (not a DayCent input)")


# --------------------------- C13 temporal plausibility --------------------------
def c13(d):
    rel = "Implausibly fast SOC change between initial and end values usually means a unit or depth mismatch, which would mis-calibrate DayCent."
    g0 = d[(d.paper == "Ghosh_2017") & (d.variable == "SOC") & (d.category == "soil_initial")].iloc[0]
    for site in ("IIPR_Kanpur_Lowland", "IIPR_Kanpur_Upland"):
        toc = d[(d.paper == "Ghosh_2017") & (d.site == site) & (d.variable == "TOC") & (d.depth_top_cm == "0")]
        lo, hi = toc.value_num.min(), toc.value_num.max()
        log("C13", "Initial vs end SOC rate of change (if Table TOC were g/kg)", rel, "Ghosh_2017", site, "FAIL",
            f"2.8 g/kg (2003) -> {lo}-{hi} '?/kg' (2011) = x{lo / 2.8:.1f}-{hi / 2.8:.1f} in 8 yr, incl. unfertilised control",
            "< ~2-3%/yr relative change typical", "human_review: supports TOC unit = Mg C/ha (see C10); not converted",
            list(toc.record_id) + [g0.record_id])
    base = d[(d.paper == "Pandey_2012") & (d.variable == "SOC") & (d.year == "2003")].iloc[0]
    for _, r in d[(d.paper == "Pandey_2012") & (d.variable == "SOC") & (d.year == "2009")].iterrows():
        rate = (r.value_num / base.value_num - 1) * 100 / 6
        st = "WARN" if rate > 10 else "PASS"
        log("C13", "Initial vs end SOC rate of change", rel, "Pandey_2012", r.treatment, st,
            f"{base.value}% -> {r.value}% ({rate:.1f}%/yr relative)", "<= 10 %/yr relative",
            "human_review (very fast accrual for 6 yr; check sampling depth/BD)" if st == "WARN" else "documented",
            [r.record_id] if st == "WARN" else [])
    s0 = d[(d.paper == "Sarkar_2011") & (d.variable == "SOC") & (d.category == "soil_initial") & (d.depth_top_cm == "0")].iloc[0]
    end = d[(d.paper == "Sarkar_2011") & (d.variable == "SOC") & (d.category == "soil_end")]
    lo, hi = end.value_std.astype(float).min(), end.value_std.astype(float).max()
    log("C13", "Initial vs end SOC rate of change (assuming end SOC is 0-15 cm)", rel, "Sarkar_2011", "all factor levels", "PASS",
        f"{s0.value_std} g/kg -> {lo}-{hi} g/kg in 2.3 yr", "plausible", "documented")


# --------------------------- C15 dates / seasons --------------------------------
def c15(d):
    rel = "DayCent schedule events must be chronological and crop seasons agronomically possible."
    P_ = d[d.paper == "Pandey_2012"]
    for yr in ("2009", "2010"):
        sow = pd.to_datetime(P_[(P_.year == yr) & (P_.variable == "sowing_date")].date.iloc[0])
        tp = pd.to_datetime(P_[(P_.year == yr) & (P_.variable == "transplanting_date")].date.iloc[0])
        hv = pd.to_datetime(P_[(P_.year == yr) & (P_.variable == "harvest_date")].date.iloc[0])
        ok = sow < tp < hv and 90 <= (hv - sow).days <= 170
        log("C15", "Event chronology & season length (rice)", rel, "Pandey_2012", yr, "PASS" if ok else "FAIL",
            f"sow {sow.date()} < transplant {tp.date()} < harvest {hv.date()}; {(hv - sow).days} d", "90-170 d", "documented")
    ch = d[(d.paper == "Ghosh_2017") & (d.variable == "crop_season_seed_to_seed") & (d.crop == "chickpea")]
    log("C15", "Crop season plausibility", rel, "Ghosh_2017", "chickpea 'April (1) - June (1)' (Table 1)", "FAIL",
        "winter pulse replacing wheat listed as April-June, overlapping June rice/maize sowing", "~Oct/Nov - Mar/Apr",
        "human_review (not used to build schedule)", list(ch.record_id))
    for crop in ("rice", "wheat", "maize"):
        s = d[(d.paper == "Ghosh_2017") & (d.variable == "crop_season_seed_to_seed") & (d.crop == crop)]
        log("C15", "Crop season plausibility", rel, "Ghosh_2017", f"{crop}: {s.value_text.iloc[0]}", "PASS",
            "consistent with kharif/rabi calendar", "", "documented")


# --------------------------- C16 duplicate patterns -------------------------------
def c16(d):
    rel = "Identical values across different treatments can indicate a copy-paste error in the source table."
    s = d[(d.paper == "Sarkar_2011") & (d.variable == "bulk_density") & (d.category == "soil_end")]
    for sysn, (a, b) in [("TR-W-F", ("T1", "T2")), ("DR-W-F", ("T3", "T4"))]:
        va = s[s.treatment.str.startswith(f"{sysn}:{a}x")].sort_values(["treatment", "depth_top_cm"])
        vb = s[s.treatment.str.startswith(f"{sysn}:{b}x")].sort_values(["treatment", "depth_top_cm"])
        same = list(va.value_num) == list(vb.value_num)
        log("C16", "Duplicate value pattern across treatments (BD after rice 2003)", rel, "Sarkar_2011",
            f"{a} vs {b} ({len(va)} values each)", "WARN" if same else "PASS",
            "identical BD in all 12 tillage x residue x depth cells" if same else "values differ",
            "tillage-specific values", "human_review (possible copy error; Ksat differs)" if same else "documented",
            list(va.record_id) + list(vb.record_id) if same else [])


# --------------------------- C18 geolocation ------------------------------------
# Approximate town centroids (external reference, decimal degrees) used only for a
# plausibility test; NOT written into the dataset.
GAZETTEER = {"Pandey_2012": ("Varanasi", 25.317, 82.974), "Ghosh_2017": ("Kanpur", 26.449, 80.331),
             "Sarkar_2011": ("Kharagpur", 22.346, 87.232)}


def hav(lat1, lon1, lat2, lon2):
    R = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    return 2 * R * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def c18(d):
    rel = "Coordinates select the weather data/grid cell for DayCent; a 100 km error changes the climate driver."
    for paper, (town, la, lo) in GAZETTEER.items():
        g = d[d.paper == paper]
        lat = g[g.variable == "latitude"].value_num.iloc[0]
        lon = g[g.variable == "longitude"].value_num.iloc[0]
        km = hav(lat, lon, la, lo)
        st = "PASS" if km <= 25 else "WARN"
        log("C18", "Geolocation plausibility vs named town (external gazetteer)", rel, paper,
            f"({lat}, {lon}) vs {town} ({la}, {lo})", st, f"{km:.0f} km", "<= 25 km",
            "documented" if st == "PASS" else "human_review (coordinates kept as printed)",
            [] if st == "PASS" else list(g[g.variable.isin(["latitude", "longitude"])].record_id))


# --------------------------- C19 duplicate / conflicting records -----------------
def c19(d):
    rel = "Two different values for the same key would make the DayCent input ambiguous."
    key = ["paper", "site", "category", "treatment", "crop", "year", "depth_top_cm", "variable", "value_text"]
    num_ = d[d.value_num.notna()]
    dup = num_[num_.duplicated(key, keep=False)]
    conflict = dup.groupby(key).filter(lambda g: g.value_num.nunique() > 1)
    for paper in sorted(set(d.paper)):
        c = conflict[conflict.paper == paper]
        log("C19", "No conflicting duplicate records", rel, paper, "all numeric records",
            "PASS" if c.empty else "FAIL", f"{len(c)} conflicting", "0", "documented" if c.empty else "human_review",
            list(c.record_id))


# --------------------------- C17 completeness vs DayCent needs ------------------
REQUIRED = [
    ("Site and location", "latitude"), ("Site and location", "longitude"), ("Site and location", "elevation"),
    ("Site and location", "site_name"), ("Site and location", "climate_zone"),
    ("Initial soil layers", "layer depths"), ("Initial soil layers", "sand"), ("Initial soil layers", "silt"),
    ("Initial soil layers", "clay"), ("Initial soil layers", "bulk_density"), ("Initial soil layers", "pH"),
    ("Initial soil layers", "field_capacity"), ("Initial soil layers", "wilting_point"), ("Initial soil layers", "Ksat"),
    ("Initial soil layers", "SOC"),
    ("Crop and rotation", "crop names"), ("Crop and rotation", "rotation order"), ("Crop and rotation", "sowing date"),
    ("Crop and rotation", "harvest date"), ("Crop and rotation", "grain yield"), ("Crop and rotation", "straw yield"),
    ("Tillage", "implement"), ("Tillage", "timing"), ("Tillage", "depth"),
    ("Fertiliser and organic inputs", "N rate"), ("Fertiliser and organic inputs", "P rate"), ("Fertiliser and organic inputs", "K rate"),
    ("Fertiliser and organic inputs", "product type"), ("Fertiliser and organic inputs", "application date/timing"),
    ("Fertiliser and organic inputs", "manure/compost/FYM rate"), ("Fertiliser and organic inputs", "residue retained/removed"),
    ("Fertiliser and organic inputs", "residue amount"),
    ("Irrigation", "date"), ("Irrigation", "amount per irrigation"), ("Irrigation", "method"),
    ("End soil layers", "SOC"), ("End soil layers", "BD"), ("End soil layers", "depth"), ("End soil layers", "SOC method"),
    ("End soil layers", "unit"),
    ("Weather (not in template, needed by DayCent)", "daily Tmax/Tmin/precipitation"),
]
# status per paper: R = reported, P = partial, M = missing ; with a short explanation
STATUS = {
    "Pandey_2012": ["P:printed decimal, ~100 km off (C18)", "P:printed decimal, ~100 km off (C18)", "R", "R", "M:not stated",
                    "P:0-15 cm only, depth assumed", "R", "R", "R", "R", "R", "M", "M", "M", "R",
                    "R", "R", "P:rice dates only (2009-2010); wheat dates missing", "P:rice only", "P:rice, figure only (digitised)", "M",
                    "P:wheat implements; rice puddling implement missing", "P:relative to sowing; no dates", "P:30 cm wheat harrowing only",
                    "P:rice only", "P:rice only", "P:rice only", "R", "P:stage only (tillering, PI), no dates",
                    "P:no manure mentioned in paper", "R:qualitative (stubble height)", "M",
                    "M", "M", "P:flooding then supplementary, no detail",
                    "R", "P:2.53 implausible (C04)", "R:0-15 cm", "R:Walkley-Black", "R:%",
                    "P:monthly/daily only in figures"],
    "Ghosh_2017": ["R:deg-min converted", "R:deg-min converted", "R", "R", "R:sub-humid tropical",
                   "M", "M:class only", "M:class only", "M:class only", "M", "M", "M", "M", "M", "P:2.8 g/kg, depth/method unknown",
                   "R", "R", "P:week of month only", "P:week of month only", "M:% increase only (Fig. 4)", "M",
                   "P:rotary residue mixing (ORG); puddling mentioned", "P:residue mixing before each crop (ORG); seedbed tillage timing not reported", "M",
                   "R:Table 1 (RDF)", "R:P2O5", "R:K2O", "R", "R:DAS/DAT splits",
                   "R:5 Mg/ha + C,N,P,K content", "P:ORG retained; CT/RDF not stated", "P:cumulative C only (Table 2)",
                   "M", "M", "M:number of irrigations only",
                   "P:unit not stated (likely Mg C/ha)", "M", "R:0-60 cm (60-80 not reported)", "R:W-B x 1.33", "M:not stated",
                   "P:annual means only"],
    "Sarkar_2011": ["R:deg-min converted", "R:deg-min converted", "R", "R", "R:subhumid subtropical",
                    "R:0-15/15-30/30-45", "R", "R", "R", "R", "R", "M", "M", "R", "R",
                    "R", "R", "P:month only", "P:month only", "R:marginal means", "M",
                    "R", "P:month only", "P:dry tillage depths; puddling depth missing",
                    "R:0-120 factor", "R:50 P2O5", "R:50 K2O", "R", "P:growth stages, no dates",
                    "P:no manure mentioned in paper", "R:factorial", "R:4 t/ha",
                    "M", "P:wheat 6 cm/event at IW/CPE 1.0; count missing", "M",
                    "P:depth not stated (C05)", "R:after rice 2003", "P:SOC depth missing", "R:modified W-B", "R:g/kg",
                    "P:daily rainfall figure only"],
}


def c17(d):
    rel = "Shows which DayCent inputs must come from defaults, external databases or the authors."
    rows = []
    for paper, sts in STATUS.items():
        assert len(sts) == len(REQUIRED)
        for (cat, var), s in zip(REQUIRED, sts):
            code, _, expl = s.partition(":")
            rows.append(dict(paper=paper, category=cat, variable=var, status={"R": "reported", "P": "partial", "M": "missing"}[code],
                             detail=expl))
        n = {k: sum(x.startswith(k) for x in sts) for k in "RPM"}
        log("C17", "Completeness vs DayCent input requirements", rel, paper, f"{len(REQUIRED)} required items",
            "INFO", f"reported {n['R']}, partial {n['P']}, missing {n['M']}", "all reported", "documented (Missing_Data sheet)")
    pd.DataFrame(rows).to_csv(QAQC_DIR / "completeness_matrix.csv", index=False)


# --------------------------- derived fertiliser values ---------------------------
def derived_fert(d):
    for _, r in d[d.unit.isin(["kg P2O5/ha", "kg K2O/ha"])].iterrows():
        f, u = (0.4364, "kg P/ha") if "P2O5" in r.unit else (0.8301, "kg K/ha")
        DERIVED.append(dict(paper=r.paper, site=r.site, category=r.category, treatment=r.treatment, year=r.year,
                            depth_top_cm="", depth_bottom_cm="", variable=r.variable + "_elemental", value=round(r.value_num * f, 2),
                            unit=u, formula=f"{r.value} {r.unit} x {f}", inputs=r.record_id, status="ok", crop=r.crop))


# --------------------------- C14 independent table re-parse -------------------------
def c14(d):
    rel = ("Catches transposed rows/columns and typos that C02 (presence on page) cannot: every table value must "
           "appear in the PDF in the printed order.")
    import verify_tables
    src = d[d.category != "qaqc_reference"].copy()
    for r in verify_tables.run(src):
        log("C14", "Independent table re-parse (ordered match against PDF text layer)", rel, r["paper"],
            f"{r['table']} (p.{r['page']}, {r['n_values']} values)", "PASS" if r["ok"] else "FAIL",
            f"{r['n_matched']}/{r['n_expected']} in order, max gap {r['max_skip']} tokens (allowed {r['skip_allowed']})",
            "all values in printed order", "documented" if r["ok"] else "human_review",
            [] if r["ok"] else r["record_ids"])


def main():
    QAQC_DIR.mkdir(exist_ok=True)
    d = load()
    for fn in (c01, c02, c03, c04, c05, c06_c07, c08, c09, c10, c11, c12, c13, c15, c16, c17, c18, c19, c14, derived_fert):
        fn(d)
    d["qaqc_flags"] = d.record_id.map(lambda r: ";".join(sorted(FLAGS.get(r, []))))
    d["review_required"] = d.record_id.map(lambda r: r in REVIEW)
    d["daycent_usable"] = ~d.qaqc_flags.str.contains(r"C04:FAIL|C03:FAIL")
    d.drop(columns=["value_num", "dtop", "dbot"]).to_csv(QAQC_DIR / "dataset_qaqc.csv", index=False)
    lg = pd.DataFrame(LOG)
    lg.insert(0, "log_id", [f"Q{i:04d}" for i in range(1, len(lg) + 1)])
    lg.to_csv(QAQC_DIR / "qaqc_log.csv", index=False)
    pd.DataFrame(DERIVED).to_csv(QAQC_DIR / "derived_values.csv", index=False)
    summ = lg.groupby(["check_id", "status"]).size().unstack(fill_value=0)
    print(summ.to_string())
    print(f"\n{len(lg)} log rows; {int(d.review_required.sum())} records need human review; "
          f"{int((~d.daycent_usable).sum())} records withheld from DayCent drafts")


if __name__ == "__main__":
    main()
