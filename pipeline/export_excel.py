"""
Step 6 - Export DayCent-ready Excel workbooks.

outputs/DayCent_inputs_ALL.xlsx            all three papers
outputs/<paper>_DayCent_inputs.xlsx        one workbook per paper
qaqc/QAQC_log.xlsx                         full QAQC log + review queue

Sheet design: long/tidy "evidence" sheets per input category (one row per
reported value, with page/table source, printed unit, standardised unit and
QAQC flags) feed three draft DayCent tables (site.100 parameters, soils.in
layers, schedule events). A draft value is left blank - never guessed - when
the paper does not report it or when QAQC withheld it; every estimate that is
not from the paper (pedotransfer FC/WP, Köppen zone) sits in its own clearly
labelled column.
"""
import math
import sys
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import OUTPUTS, PAPERS, QAQC_DIR  # noqa: E402

HDR = PatternFill("solid", fgColor="1F4E78")
REVIEW = PatternFill("solid", fgColor="FCE4D6")
WITHHELD = PatternFill("solid", fgColor="F8CBAD")
ESTIMATE = PatternFill("solid", fgColor="DDEBF7")

EVIDENCE_COLS = ["record_id", "paper", "site", "treatment", "treatment_level", "crop", "year", "date",
                 "depth_top_cm", "depth_bottom_cm", "variable", "value", "value_text", "se", "unit",
                 "value_std", "unit_std", "method", "page", "location", "source_type", "qaqc_flags",
                 "review_required", "daycent_usable", "note"]

KOPPEN = {  # external reference, NOT from the papers
    "BHU_Varanasi": "Cwa (humid subtropical, dry winter)",
    "IIPR_Kanpur_Lowland": "Cwa (humid subtropical, dry winter)",
    "IIPR_Kanpur_Upland": "Cwa (humid subtropical, dry winter)",
    "IIT_Kharagpur": "Aw (tropical savanna)",
}

ASSUMPTIONS = [
    ("A-P1", "Pandey_2012", "2003 baseline soil (Table 1) assigned to 0-15 cm", "Table 1 gives no depth; Sect 2.5 describes 0-15 cm sampling for BD and other analyses", "Soil_Initial, DayCent_soils_in", "Medium"),
    ("A-P2", "Pandey_2012", "2003 baseline measured on RCT-WCT plots applies to all four treatments", "Measured 'at the start of tillage experiment' (Table 1 caption)", "Soil_Initial", "Low"),
    ("A-P3", "Pandey_2012", "Rice fertiliser (150-75-75) applied every year 2003-2010; wheat fertiliser unknown", "Sect 2.2 describes 2009-2010; 'followed every year' sentence follows herbicide text", "Schedule", "Medium"),
    ("A-P4", "Pandey_2012", "Rice grain yield digitised from vector Fig. 8 (±7 kg/ha reading error)", "pipeline/digitise_figures.py", "Crop_Rotation", "Low"),
    ("A-P5", "Pandey_2012", "Season rainfall 462.0 / 771.9 mm refers to the rice season shown in Fig. 2", "Sect 3.2.1 context", "Site", "Low"),
    ("A-G1", "Ghosh_2017", "Coordinates 26°27'N 80°14'E converted to 26.45, 80.2333", "Rendered p.430; text layer lost symbols", "Site", "Low"),
    ("A-G2", "Ghosh_2017", "Tables 3-4 TOC/fractions most likely Mg C/ha per 20-cm layer - NOT converted", "QAQC C10 (= Fig. 2 Mg C/ha), C13 (x5-7 change impossible as g/kg)", "Soil_End", "High - confirm with authors"),
    ("A-G3", "Ghosh_2017", "Residues removed under CT and RDF (only ORG stated as incorporating residues)", "Methods p.431 describe residue return only for ORG", "Schedule", "Medium"),
    ("A-G4", "Ghosh_2017", "FYM 5 Mg/ha applied once a year before the rainy-season crop", "p.431 'well in advance before sowing of rainy season crops'", "Schedule", "Low"),
    ("A-G5", "Ghosh_2017", "Table 1 N-P-K rates are N-P2O5-K2O", "Methods p.430 'nitrogen (N), phosphorus (P2O5) and potassium (K2O) (kg ha-1)'", "Fertiliser_Organic", "Low"),
    ("A-G6", "Ghosh_2017", "Soil sampling year = 2011 (8-year experiment 2003-2011)", "p.430", "Soil_End", "Low"),
    ("A-S1", "Sarkar_2011", "Coordinates 22°19'N 87°19'E converted to 22.3167, 87.3167", "p.265", "Site", "Low"),
    ("A-S2", "Sarkar_2011", "Wheat received the same 50 kg P2O5 + 50 kg K2O as rice", "p.267 'after application of P and K, similarly as described in the case of rice'", "Fertiliser_Organic", "Medium"),
    ("A-S3", "Sarkar_2011", "End SOC (Table 2) depth NOT assumed; values kept without layer", "Depth not stated (QAQC C05)", "Soil_End", "n/a"),
    ("A-S4", "Sarkar_2011", "Table 1 soil properties = pre-experiment state (June 2001)", "p.274 'at start ... June 2001'", "Soil_Initial", "Low"),
    ("A-S5", "Sarkar_2011", "Residue rate 4 t/ha basis (fresh/dry) unknown; not converted to C", "p.267", "Fertiliser_Organic", "Medium"),
    ("A-X1", "all", "Field capacity / wilting point estimated with Saxton & Rawls (2006) PTF from sand, clay and OM - ESTIMATE columns only", "Saxton K.E., Rawls W.J. (2006) SSSAJ 70:1569-1578", "DayCent_soils_in", "Medium - replace with measured values if available"),
    ("A-X2", "all", "Organic matter = SOC x 1.724 (van Bemmelen factor) for PTF and soils.in OM fraction", "Conventional factor", "DayCent_soils_in", "Medium"),
    ("A-X3", "all", "Köppen climate class from external climate maps (not in papers)", "Köppen-Geiger classification; verify against Beck et al. (2018) 1-km map", "Site", "Medium"),
    ("A-X4", "all", "P2O5 x 0.4364 = P; K2O x 0.8301 = K; kg/ha / 10 = g/m2", "Stoichiometry", "derived values", "Low"),
    ("A-X5", "all", "Ksat cm/day / 86400 = cm/s for soils.in", "Unit conversion", "DayCent_soils_in", "Low"),
]

DAYCENT_MAP = [
    ("Site and location", "latitude / longitude", "site.100 SITLAT / SITLNG; also selects weather grid cell", "decimal degrees"),
    ("Site and location", "elevation", "site.100 ELEV (used for snow/air pressure); weather file metadata", "m"),
    ("Site and location", "climate zone", "documentation only; DayCent needs a daily weather file (.wth: Tmax, Tmin, precip)", "-"),
    ("Initial soil layers", "layer depths", "soils.in columns 1-2 (upper/lower depth)", "cm"),
    ("Initial soil layers", "bulk density", "soils.in col 3; site.100 BULKD", "g cm-3"),
    ("Initial soil layers", "field capacity / wilting point", "soils.in col 4 / col 5", "volumetric fraction"),
    ("Initial soil layers", "sand / clay (silt)", "soils.in col 8 / col 9 (fractions); site.100 SAND, SILT, CLAY", "fraction 0-1"),
    ("Initial soil layers", "SOC", "soils.in col 10 (organic matter fraction); site.100 initial SOM pools (SOM1CI..SOM3CI)", "fraction / g C m-2"),
    ("Initial soil layers", "Ksat", "soils.in col 12", "cm s-1"),
    ("Initial soil layers", "pH", "soils.in col 13; site.100 PH", "-"),
    ("Crop and rotation", "crop, cultivar, rotation", "schedule (.sch) CROP events referencing crop.100 options", "-"),
    ("Crop and rotation", "sowing / harvest dates", "schedule PLTM (planting) and HARV events (day of year)", "DOY"),
    ("Crop and rotation", "grain / straw yield", "not an input: calibration / validation target for crop.100 parameters", "g C m-2 (convert)"),
    ("Tillage", "implement, timing, depth", "schedule CULT events referencing cult.100 options (mixing/decomposition multipliers)", "-"),
    ("Fertiliser and organic inputs", "N, P, K rate, product, date", "schedule FERT events referencing fert.100 (FERAMT g m-2)", "g m-2"),
    ("Fertiliser and organic inputs", "manure / FYM / residue", "schedule OMAD events (omad.100: amount g C m-2, C:N); HARV option controls residue removal", "g C m-2"),
    ("Irrigation", "date, amount, method", "schedule IRRI events (irri.100); rice flooding via irrigation/flood options", "cm"),
    ("End soil layers", "SOC, BD, depth, method", "not an input: validation target (SOC stock g C m-2 = conc x BD x depth)", "g C m-2"),
]


# -------------------------------------------------------------------- helpers
def saxton_rawls(sand_pct, clay_pct, om_pct):
    """Saxton & Rawls (2006) Table 1, normal density. Returns (theta33, theta1500) in m3/m3."""
    S, C, OM = sand_pct / 100, clay_pct / 100, om_pct
    t1500t = -0.024 * S + 0.487 * C + 0.006 * OM + 0.005 * S * OM - 0.013 * C * OM + 0.068 * S * C + 0.031
    t1500 = t1500t + (0.14 * t1500t - 0.02)
    t33t = -0.251 * S + 0.195 * C + 0.011 * OM + 0.006 * S * OM - 0.027 * C * OM + 0.452 * S * C + 0.299
    t33 = t33t + (1.283 * t33t ** 2 - 0.374 * t33t - 0.015)
    return round(t33, 3), round(t1500, 3)


def style(ws, df, highlight=True, estimate_cols=()):
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(row=1, column=j)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HDR
        c.alignment = Alignment(wrap_text=True, vertical="top")
        q = df[col].astype(str).str.len().quantile(0.9) if len(df) else 10
        q = 10 if pd.isna(q) else int(q)
        width = min(60, max(10, q + 2, len(str(col)) + 2))
        ws.column_dimensions[get_column_letter(j)].width = width
        if col in estimate_cols:
            for i in range(2, len(df) + 2):
                ws.cell(row=i, column=j).fill = ESTIMATE
    ws.freeze_panes = "B2"
    if len(df):
        ws.auto_filter.ref = ws.dimensions
    if highlight and "review_required" in df.columns:
        rr = list(df.columns).index("review_required") + 1
        du = list(df.columns).index("daycent_usable") + 1 if "daycent_usable" in df.columns else None
        for i in range(2, len(df) + 2):
            fill = None
            if du and str(ws.cell(row=i, column=du).value) == "False":
                fill = WITHHELD
            elif str(ws.cell(row=i, column=rr).value) == "True":
                fill = REVIEW
            if fill:
                for j in range(1, len(df.columns) + 1):
                    ws.cell(row=i, column=j).fill = fill


def write(writer, name, df, **kw):
    df.to_excel(writer, sheet_name=name, index=False)
    style(writer.sheets[name], df, **kw)


def pick(d, cats):
    """Evidence sheet: assignment template columns first, then the full provenance/QAQC columns."""
    s = d[d.category.isin(cats)][EVIDENCE_COLS].reset_index(drop=True)
    def depth(r):
        if r.depth_top_cm == "":
            return ""
        f = lambda x: f"{float(x):g}"
        return f"{f(r.depth_top_cm)}-{f(r.depth_bottom_cm)}"
    def shown(r):
        if r.value != "":
            return r.value
        if r.date != "" and r.value_text != "":
            return f"{r.date} ({r.value_text})"
        return r.date or r.value_text
    tmpl = pd.DataFrame({
        "paper_name": s.paper, "Site_name": s.site, "treatment": s.treatment, "crop": s.crop, "year": s.year,
        "depth_cm": s.apply(depth, axis=1) if len(s) else [],
        "variable": s.variable, "value": s.apply(shown, axis=1) if len(s) else [],
        "unit": s.unit,
        "Source": ("PDF p." + s.page + " / " + s.location + " (" + s.source_type + ")") if len(s) else [],
    })
    rest = s.drop(columns=["paper", "site", "treatment", "crop", "year", "variable", "value", "unit"])
    return pd.concat([tmpl, rest], axis=1)


# -------------------------------------------------------------- DayCent drafts
def site100(d):
    rows = []
    for (paper, site), g in d[d.category != "qaqc_reference"].groupby(["paper", "site"]):
        def sv(var):
            s = g[(g.variable == var) & (g.category == "site")]
            return s.value.iloc[0] if len(s) else ""
        top = g[(g.category == "soil_initial") & (g.depth_top_cm.isin(["0", "0.0"])) & (g.daycent_usable == "True")]
        def tv(var, frac=False):
            s = top[top.variable == var]
            if s.empty or s.value_std.iloc[0] == "":
                return ""
            v = float(s.value_std.iloc[0])
            return round(v / 100, 4) if frac else v
        cz = g[(g.variable == "climate_zone")].value_text
        rows.append(dict(paper=paper, site=site, SITLAT=sv("latitude"), SITLNG=sv("longitude"), ELEV_m=sv("elevation"),
                         SAND=tv("sand", True), SILT=tv("silt", True), CLAY=tv("clay", True), BULKD=tv("bulk_density"),
                         PH=tv("pH"), climate_zone_reported=cz.iloc[0] if len(cz) else "",
                         climate_koppen_EXTERNAL=KOPPEN.get(site, ""),
                         source="top layer of initial soil (Soil_Initial sheet)",
                         comments={"Pandey_2012": "Coordinates ~100 km from Varanasi (QAQC C18) - verify before selecting weather data. Soil = 2003 baseline, depth assumed 0-15 cm (A-P1).",
                                   "Ghosh_2017": "No sand/silt/clay, BD or pH reported (texture class 'sandy loam' only): obtain from authors or a soil database (e.g. SoilGrids) - left blank.",
                                   "Sarkar_2011": "Complete for 0-15 cm."}[paper]))
    return pd.DataFrame(rows)


def soils_in(d):
    rows = []
    ini = d[(d.category == "soil_initial") & (d.depth_top_cm != "") & (d.value_std != "")]
    for (paper, site, dt, db), g in ini.groupby(["paper", "site", "depth_top_cm", "depth_bottom_cm"]):
        v = {r.variable: (float(r.value_std), r.daycent_usable == "True") for _, r in g.iterrows()}
        def val(k):
            return v[k][0] if k in v and v[k][1] else None
        sand, clay, bd, soc, ks, ph = val("sand"), val("clay"), val("bulk_density"), val("SOC"), val("Ksat"), val("pH")
        om_pct = soc * 1.724 / 10 if soc is not None else None
        fc = wp = None
        if sand is not None and clay is not None and om_pct is not None:
            fc, wp = saxton_rawls(sand, clay, om_pct)
        rows.append({
            "paper": paper, "site": site, "1_upper_depth_cm": float(dt), "2_lower_depth_cm": float(db),
            "3_bulk_density_g_cm3": bd, "4_field_capacity_ESTIMATE_SR2006": fc, "5_wilting_point_ESTIMATE_SR2006": wp,
            "6_evap_coef": None, "7_root_fraction": None,
            "8_sand_fraction": round(sand / 100, 4) if sand is not None else None,
            "9_clay_fraction": round(clay / 100, 4) if clay is not None else None,
            "10_OM_fraction": round(om_pct / 100, 5) if om_pct is not None else None,
            "11_deltamin": None, "12_ksat_cm_s": f"{ks / 86400:.3e}" if ks is not None else None, "13_pH": ph,
            "status": "DRAFT: FC/WP are pedotransfer estimates (blue); cols 6, 7, 11 are model-setup choices, not paper data; "
                      "DayCent's standard layer scheme (0-2, 2-5, 5-10, 10-20, 20-30, 30-45 ... cm) requires splitting these layers.",
        })
    for site in ("IIPR_Kanpur_Lowland", "IIPR_Kanpur_Upland"):
        rows.append({"paper": "Ghosh_2017", "site": site, "status": "NO initial layer data reported except SOC 2.8 g/kg (depth unknown) - soils.in cannot be built from the paper."})
    return pd.DataFrame(rows)


def ev(paper, site, treatment, crop, timing, event, description, amount="", unit="", status="reported", source=""):
    """One schedule event. amount_g_m2_elemental converts kg/ha to DayCent g m-2 on an elemental basis
    (N as N, P2O5 x 0.4364 -> P, K2O x 0.8301 -> K, kg C -> g C); left blank when the basis is unknown."""
    factor = None
    if unit.startswith("kg N/ha") or unit.startswith("kg C/ha"):
        factor = 1.0
    elif unit.startswith("kg P2O5"):
        factor = 0.4364
    elif unit.startswith("kg K2O"):
        factor = 0.8301
    g = ""
    if factor is not None and amount != "":
        try:
            g = round(float(amount) * factor / 10, 2)
        except ValueError:
            lo, hi = str(amount).split("-")
            g = f"{float(lo) * factor / 10:g}-{float(hi) * factor / 10:g}"
    return dict(paper=paper, site=site, treatment=treatment, crop=crop, timing=timing, daycent_event=event,
                description=description, amount=amount, unit=unit, amount_g_m2_elemental=g, status=status, source=source)


def schedule():
    E = []
    P, PS = "Pandey_2012", "BHU_Varanasi"
    for t in ["RCT-WCT", "RCT-WNT", "RNT-WCT", "RNT-WNT"]:
        rice_ct = t.startswith("RCT")
        wheat_ct = t.endswith("WCT")
        for yr, tp, hv in [(2009, "16 Jul", "30 Oct"), (2010, "19 Jul", "03 Nov")]:
            if rice_ct:
                E.append(ev(P, PS, t, "rice", f"before {tp} {yr}", "CULT", "Puddling: repeated tillage + final tilling and planking in standing water (custom cult.100 option)", status="reported (implement/depth missing)", source="p.134 Sect 2.1"))
                E.append(ev(P, PS, t, "rice", f"{tp} {yr}", "CROP / PLTM", "Transplant rice cv PHB-71 (nursery sown 20 Jun)", source="p.135 Sect 2.2"))
            else:
                E.append(ev(P, PS, t, "rice", f"20 Jun {yr}", "CROP / PLTM", "Direct sowing of rice cv PHB-71 with zero-till drill; no tillage", source="p.135 Sect 2.2"))
            E.append(ev(P, PS, t, "rice", "at sowing/transplanting", "FERT", "15:15:15 NPK complex (basal): N", 75, "kg N/ha", source="p.135 Sect 2.2"))
            E.append(ev(P, PS, t, "rice", "at sowing/transplanting", "FERT", "15:15:15 NPK complex (basal): P2O5 / K2O = 75 / 75 kg/ha (P 32.7, K 62.3 kg/ha)", 75, "kg P2O5/ha", source="p.135 Sect 2.2"))
            E.append(ev(P, PS, t, "rice", "critical tillering (date not reported)", "FERT", "Urea top-dressing", 37.5, "kg N/ha", "reported (date missing)", "p.135 Sect 2.2"))
            E.append(ev(P, PS, t, "rice", "panicle initiation (date not reported)", "FERT", "Urea top-dressing", 37.5, "kg N/ha", "reported (date missing)", "p.135 Sect 2.2"))
            E.append(ev(P, PS, t, "rice", "transplanting -> tillering", "IRRI", "Continuous flooding, then moderate moisture by rain/supplementary irrigation", status="MISSING amounts/dates", source="p.137, p.139"))
            E.append(ev(P, PS, t, "rice", f"{hv} {yr}", "HARV", "Manual harvest; " + ("<5 cm stubble left, roots incorporated (straw removed)" if rice_ct else "20 cm standing stubble left on field"), source="p.134-135"))
            E.append(ev(P, PS, t, "wheat", f"after rice harvest {yr} (date not reported)", "CULT" if wheat_ct else "-",
                        "1 disk ploughing + 2 harrowings (~30 cm) by cultivator + planking" if wheat_ct else "No tillage: zero-till drill",
                        status="reported (date missing)", source="p.134 Sect 2.1"))
            E.append(ev(P, PS, t, "wheat", "not reported", "CROP / PLTM / HARV / FERT / IRRI", "Wheat cv HD 2824: sowing & harvest dates, fertiliser, irrigation NOT reported", status="MISSING", source="-"))
    for site, rots in [("IIPR_Kanpur_Lowland", ["RW", "RWRC"]), ("IIPR_Kanpur_Upland", ["MW", "MWMC"])]:
        G = "Ghosh_2017"
        kh = "rice" if "Lowland" in site else "maize"
        win = {"rice": "June wk2 - Oct wk4", "maize": "June wk3 - Oct wk3"}[kh]
        for rot in rots:
            for nm in ["CT", "RDF", "ORG"]:
                t = f"{rot}-{nm}"
                if nm == "ORG":
                    E.append(ev(G, site, t, kh, "well before kharif sowing, annually", "OMAD", "FYM 5 Mg/ha (~448 kg C, 28 N, 9 P, 26 K per ha)", 448, "kg C/ha", source="p.431"))
                E.append(ev(G, site, t, kh, win + " (seed to seed)", "CROP / PLTM / HARV", f"{kh} ({'Pant Dhan 12' if kh == 'rice' else 'Azad Uttam'}); exact dates not reported", status="partial (week of month)", source="Table 1"))
                if kh == "rice":
                    E.append(ev(G, site, t, kh, "before transplanting", "CULT", "Puddling (mentioned only in discussion)", status="partial", source="p.433"))
                if nm == "RDF":
                    E.append(ev(G, site, t, kh, "basal; 25 and 45 DAT/DAS", "FERT", "Urea N in 3 equal splits (1/3 basal); DAP + MOP basal (60 P2O5, 40 K2O); also gypsum 20 kg S, ZnSO4 25 kg, borax 10 kg/ha (timing/frequency not stated)", 120, "kg N/ha", source="Table 1; p.430-431"))
                E.append(ev(G, site, t, kh, "need-based", "IRRI", f"{'8-10' if kh == 'rice' else '2'} irrigations per season (4-yr average); amount/method not reported", status="partial", source="Table 1"))
                E.append(ev(G, site, t, kh, "harvest", "HARV", "Residues chopped (rotary) & incorporated before next crop" if nm == "ORG" else "Residue fate not reported (assume removed, A-G3)",
                            status="reported" if nm == "ORG" else "ASSUMED", source="p.431"))
                winter = ["wheat"] if rot in ("RW", "MW") else ["wheat (yr 1)", "chickpea (yr 2)"]
                for w in winter:
                    wc = w.split()[0]
                    E.append(ev(G, site, t, wc, "Nov wk3 - Mar wk3" if wc == "wheat" else "Table 1 says Apr wk1 - Jun wk1 (implausible, C15)", "CROP / PLTM / HARV",
                                f"{w} ({'PBW 343' if wc == 'wheat' else ('KWR 108' if kh == 'rice' else 'DCP-92-3')})",
                                status="partial" if wc == "wheat" else "REVIEW", source="Table 1"))
                    if nm == "RDF":
                        E.append(ev(G, site, t, wc, "basal; 21 and 45 DAS" if wc == "wheat" else "basal", "FERT",
                                    "Urea + DAP + MOP" + (" (60 P2O5, 40 K2O)"), 120 if wc == "wheat" else 20, "kg N/ha", source="Table 1"))
                    E.append(ev(G, site, t, wc, "need-based", "IRRI", f"{'5' if wc == 'wheat' else '2'} irrigations (4-yr average)", status="partial", source="Table 1"))
    S, SS = "Sarkar_2011", "IIT_Kharagpur"
    for sysn, tills in [("TR-W-F", ["T1", "T2"]), ("DR-W-F", ["T3", "T4"])]:
        for till in tills:
            desc = {"T1": "Intensive puddling, tractor rotavator", "T2": "Less intensive puddling, power tiller",
                    "T3": "Cultivator + disc harrow, up to 15 cm", "T4": "Cultivator, up to 7.5 cm"}[till]
            t = f"{sysn}:{till} x residue(r0w0..r1w1) x N(0-120)"
            E.append(ev(S, SS, t, "rice", "June (onset of monsoon), 2001-2003", "CULT", desc, source="p.266"))
            E.append(ev(S, SS, t, "rice", "after tillage", "FERT", "SSP + MOP: 50 kg P2O5 + 50 kg K2O (= P 21.8, K 41.5 kg/ha)", 50, "kg P2O5/ha", source="p.266-267"))
            E.append(ev(S, SS, t, "rice", "land preparation 2002, 2003 (r0w1, r1w1)", "OMAD", "Chopped wheat straw incorporated", 4000, "kg/ha (basis unknown)", source="p.267"))
            E.append(ev(S, SS, t, "rice", "June", "CROP / PLTM", "Rice IR36 " + ("transplanted 21-d seedlings" if sysn == "TR-W-F" else "direct seeded, 20 cm rows"), status="partial (month only)", source="p.266"))
            E.append(ev(S, SS, t, "rice", "active tillering; booting", "FERT", "Urea in two equal splits (factor level N0-N120)", "0-120", "kg N/ha", status="reported (dates missing)", source="p.267"))
            E.append(ev(S, SS, t, "rice", "-", "IRRI", "Rainfed (no irrigation reported)", source="p.284, p.286"))
            E.append(ev(S, SS, t, "rice", "October", "HARV", "Cut just above ground (1 m2 sampling)", status="partial (month only)", source="p.265, p.267"))
            for wt, wd in [("t1", "Cultivator + disc harrow, up to 15 cm"), ("t0", "Cultivator, up to 7.5 cm")]:
                E.append(ev(S, SS, t + f" | wheat {wt}", "wheat", "November", "CULT", wd, source="p.267"))
            E.append(ev(S, SS, t, "wheat", "land preparation (r1w0, r1w1)", "OMAD", "Rice straw incorporated (timing year conflict, C12)", 4000, "kg/ha (basis unknown)", status="REVIEW", source="p.267, p.270"))
            E.append(ev(S, SS, t, "wheat", "land preparation", "FERT", "50 kg P2O5 + 50 kg K2O (= P 21.8, K 41.5 kg/ha; inferred = rice, A-S2)", 50, "kg P2O5/ha", status="ASSUMED", source="p.267"))
            E.append(ev(S, SS, t, "wheat", "November", "CROP / PLTM", "Wheat Sonalika", status="partial (month only)", source="p.267"))
            E.append(ev(S, SS, t, "wheat", "crown root initiation; 'panicle initiation'", "FERT", "Urea two equal splits (N0-N120)", "0-120", "kg N/ha", status="reported (dates missing)", source="p.267"))
            E.append(ev(S, SS, t, "wheat", "IW/CPE = 1.0", "IRRI", "6 cm per irrigation; number/dates not reported", 6, "cm", status="partial", source="p.267"))
            E.append(ev(S, SS, t, "wheat", "April", "HARV", "Cut just above ground", status="partial (month only)", source="p.266"))
            E.append(ev(S, SS, t, "fallow", "April-June", "-", "Fallow until rice", source="p.266"))
    return pd.DataFrame(E)


def readme(scope):
    lines = [
        ("Workbook", f"DayCent-ready input dataset - {scope}"),
        ("Generated by", "pipeline/export_excel.py (run_all.py). Do not edit by hand; edit extraction/verified/verified_records.py and re-run."),
        ("Papers", "Pandey et al. 2012 (Agric Ecosyst Environ 159:133-144); Ghosh et al. 2017/2019 (Proc Natl Acad Sci India B 89:429-440); Sarkar & Kar 2011 (J Crop Improv 25:262-290)"),
        ("Row = ", "one reported value (tidy format, as in the assignment SOC example). 'value'/'unit' = exactly as printed; 'value_std'/'unit_std' = standardised by QAQC."),
        ("source", "page = PDF page (1-based); location = journal page + table/section; source_type = table | text | figure_vector | caption"),
        ("treatment_level", "full = complete treatment combination; marginal_mean = factor-level mean averaged over other factors (all Ghosh and Sarkar soil/yield data); baseline = pre-treatment soil"),
        ("Colours", "orange row = human review required; red row = withheld from DayCent drafts (failed range/unit check); blue cells = estimates NOT from the paper"),
        ("qaqc_flags", "check_id:status, see QAQC_Log sheet (C01-C19). The full log with reasons is qaqc/QAQC_log.xlsx"),
        ("DayCent drafts", "DayCent_site100, DayCent_soils_in, DayCent_schedule are drafts for conversion into site.100 / soils.in / .sch files; blank = not reported (never guessed)."),
        ("Missing for DayCent", "Daily weather (.wth), FC/WP measurements, exact event dates, irrigation amounts, straw yields - see Missing_Data sheet"),
    ]
    return pd.DataFrame(lines, columns=["item", "description"])


def build(d, paper=None):
    sub = d if paper is None else d[d.paper == paper]
    name = "ALL" if paper is None else paper
    path = OUTPUTS / (f"DayCent_inputs_{name}.xlsx" if paper is None else f"{paper}_DayCent_inputs.xlsx")
    log = pd.read_csv(QAQC_DIR / "qaqc_log.csv", dtype=str).fillna("")
    comp = pd.read_csv(QAQC_DIR / "completeness_matrix.csv", dtype=str).fillna("")
    der = pd.read_csv(QAQC_DIR / "derived_values.csv", dtype=str).fillna("")
    sched = schedule()
    s100, sin = site100(d), soils_in(d)
    if paper:
        log, comp, der = log[log.paper == paper], comp[comp.paper == paper], der[der.paper == paper]
        sched, s100, sin = sched[sched.paper == paper], s100[s100.paper == paper], sin[sin.paper == paper]
    assum = pd.DataFrame(ASSUMPTIONS, columns=["id", "paper", "assumption", "basis / source", "affects", "uncertainty"])
    if paper:
        assum = assum[assum.paper.isin([paper, "all"])]
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        write(w, "README", readme(name), highlight=False)
        write(w, "Site", pick(sub, ["site"]))
        write(w, "Treatments", pick(sub, ["treatment"]))
        write(w, "Soil_Initial", pick(sub, ["soil_initial"]))
        write(w, "Crop_Rotation", pick(sub, ["crop"]))
        write(w, "Tillage", pick(sub, ["tillage"]))
        write(w, "Fertiliser_Organic", pick(sub, ["fertiliser", "organic", "residue"]))
        write(w, "Irrigation", pick(sub, ["irrigation"]))
        write(w, "Soil_End", pick(sub, ["soil_end", "soil_intermediate"]))
        write(w, "Derived_Values", der, highlight=False)
        fig = pick(sub, ["qaqc_reference"])
        if len(fig):
            write(w, "Figure_Reference", fig)
        write(w, "DayCent_site100", s100, highlight=False, estimate_cols=("climate_koppen_EXTERNAL",))
        write(w, "DayCent_soils_in", sin, highlight=False,
              estimate_cols=("4_field_capacity_ESTIMATE_SR2006", "5_wilting_point_ESTIMATE_SR2006"))
        write(w, "DayCent_schedule", sched, highlight=False)
        write(w, "DayCent_mapping", pd.DataFrame(DAYCENT_MAP, columns=["category", "variable", "DayCent file / parameter", "DayCent unit"]), highlight=False)
        write(w, "Missing_Data", comp, highlight=False)
        write(w, "Assumptions", assum, highlight=False)
        write(w, "QAQC_Log", log, highlight=False)
        rqd = sub[sub.review_required == "True"]
        rq = pick(rqd, list(rqd.category.unique()))
        write(w, "Review_Queue", rq)
    print(f"[export] {path.relative_to(OUTPUTS.parent)}")


def main():
    OUTPUTS.mkdir(exist_ok=True)
    d = pd.read_csv(QAQC_DIR / "dataset_qaqc.csv", dtype=str).fillna("")
    build(d)
    for p in PAPERS:
        build(d, p)
    log = pd.read_csv(QAQC_DIR / "qaqc_log.csv", dtype=str).fillna("")
    summ = log.groupby(["check_id", "check_name", "status"]).size().unstack(fill_value=0).reset_index()
    with pd.ExcelWriter(QAQC_DIR / "QAQC_log.xlsx", engine="openpyxl") as w:
        write(w, "Summary", summ, highlight=False)
        write(w, "QAQC_Log", log, highlight=False)
        rqd = d[d.review_required == "True"]
        rq = pick(rqd, list(rqd.category.unique()))
        write(w, "Review_Queue", rq)
        man = pd.read_csv(QAQC_DIR / "manual_check_results.csv", dtype=str).fillna("")
        write(w, "Manual_Check", man, highlight=False)
        vc = pd.read_csv(QAQC_DIR.parent / "extraction" / "verified" / "verification_changes.csv", dtype=str).fillna("")
        write(w, "Verification_Changes", vc, highlight=False)
    print("[export] qaqc/QAQC_log.xlsx")


if __name__ == "__main__":
    main()
