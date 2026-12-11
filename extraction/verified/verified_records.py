"""
Manually verified extraction records ("gold" dataset) for the three papers.

How this file was produced
--------------------------
Every value below was transcribed from the PDF text layer AND checked against the
rendered page image (110-170 dpi) of the cited page. Where the
text layer and the rendered page disagree, the rendered page wins and the record
carries a `note` explaining the discrepancy (these cases are also picked up by
QAQC check C02 "source traceability").

Conventions
-----------
* One record = one reported value (long / tidy format, as in the assignment example).
* `value` holds the number exactly as printed (no unit conversion here; conversions
  happen in pipeline/qaqc.py and are logged). Non-numeric facts go in `value_text`.
* `unit` is the unit exactly as printed in the paper; "not stated" if the paper
  gives none. `page` is the PDF page index (1-based) AND the journal page is given
  in `location` where useful.
* `treatment_level` = "full" when the value belongs to one complete treatment
  combination, "marginal_mean" when the paper only reports a factor-level mean
  (averaged over the other factors), "site" for site-wide facts, "baseline" for
  pre-treatment soil.
* `source_type`: table | text | figure_vector (read from PDF vector geometry,
  see pipeline/digitise_figures.py) | caption.
* Nothing is inferred silently: if a fact needs an assumption it is written in
  `note` and repeated in the Assumptions sheet.

Run:  python extraction/verified/verified_records.py
Writes extraction/verified/verified_records.csv
"""
import csv
import os

FIELDS = [
    "record_id", "paper", "site", "category", "treatment", "treatment_level",
    "crop", "year", "date", "depth_top_cm", "depth_bottom_cm", "variable",
    "value", "value_text", "se", "unit", "method", "page", "location",
    "source_type", "note",
]

R = []


def add(paper, site, category, variable, value=None, unit="", page=None,
        location="", source_type="table", treatment="ALL",
        treatment_level="site", crop="", year="", date="", depth=(None, None),
        value_text="", se=None, method="", note=""):
    R.append(dict(
        paper=paper, site=site, category=category, treatment=treatment,
        treatment_level=treatment_level, crop=crop, year=year, date=date,
        depth_top_cm=depth[0], depth_bottom_cm=depth[1], variable=variable,
        value=value, value_text=value_text, se=se, unit=unit, method=method,
        page=page, location=location, source_type=source_type, note=note,
    ))


# =============================================================================
# PANDEY et al. 2012  (Agric. Ecosyst. Environ. 159:133-144)
# =============================================================================
P = "Pandey_2012"
PS = "BHU_Varanasi"

# ---- Site ------------------------------------------------------------------
add(P, PS, "site", "site_name", value_text="Agricultural Research Farm, Institute of Agricultural Sciences, Banaras Hindu University, Varanasi, India", page=2, location="p.134 Sect 2.1", source_type="text")
add(P, PS, "site", "latitude", 25.14, "deg N (as printed '25.14°N')", 2, "p.134 Sect 2.1", "text",
    note="Printed as decimal degrees. ~100 km from Varanasi city centre - see QAQC C18 (geolocation plausibility).")
add(P, PS, "site", "longitude", 82.03, "deg E (as printed '82.03°E')", 2, "p.134 Sect 2.1", "text",
    note="BHU campus is at ~83.0°E; possible typo (83.03?) - left unchanged, flagged for human review.")
add(P, PS, "site", "elevation", 76.19, "m a.s.l.", 2, "p.134 Sect 2.1", "text")
add(P, PS, "site", "climate_zone", value_text="not reported (eastern Indo-Gangetic Plains; monthly Tmin/Tmax/rainfall 2003-2010 shown only as Fig. 1)", page=3, location="p.135 Fig. 1", source_type="text")
add(P, PS, "site", "soil_classification", value_text="Inceptisol, sandy loam", page=2, location="p.134 Sect 2.1", source_type="text")
add(P, PS, "site", "experiment_period", value_text="Tillage experiment 2003-2010; GHG/yield measurements 2009 and 2010 rice seasons", page=2, location="p.134 Sect 2.1-2.2", source_type="text")
add(P, PS, "site", "experimental_design", value_text="4 tillage permutations, triplicate plots, net plot 5.25 m x 5.25 m", page=2, location="p.134 Sect 2.1", source_type="text")
add(P, PS, "site", "drainage", value_text="well drained field", page=3, location="p.135 Sect 2.2", source_type="text")
add(P, PS, "site", "season_rainfall", 462.0, "mm", 5, "p.137 Sect 3.2.1", "text", year=2009, note="Rainfall during the 2009 rice season (text; Fig. 2).")
add(P, PS, "site", "season_rainfall", 771.9, "mm", 5, "p.137 Sect 3.2.1", "text", year=2010, note="Rainfall during the 2010 rice season (text; Fig. 2).")

# ---- Treatments (declared in methods) -------------------------------------
PT = {
    "RCT-WCT": "Conventional tillage + puddling before transplanting rice; conventional tillage before wheat",
    "RCT-WNT": "Conventional tillage + puddling before transplanting rice; zero tillage (zero-till drill) wheat",
    "RNT-WCT": "Zero-till drill direct-sown rice; conventional tillage before wheat",
    "RNT-WNT": "Zero-till drill direct-sown rice; zero-till drill wheat",
}
for t, d in PT.items():
    add(P, PS, "treatment", "treatment_definition", value_text=d, page=2, location="p.134 Sect 2.1", source_type="text", treatment=t, treatment_level="full")

# ---- Initial soil (2003, Table 1, column '2003 RCT-WCT') -------------------
init_note = ("2003 baseline measured on RCT-WCT plots at start of tillage experiment; assumed representative of all "
             "4 treatments. Depth not stated for 2003 - assumed 0-15 cm from Sect 2.5 sampling description (ASSUMPTION A-P1).")
T1 = "p.135 Table 1"
add(P, PS, "soil_initial", "pH", 7.30, "-", 3, T1, se=0.01, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", note=init_note)
add(P, PS, "soil_initial", "bulk_density", 1.43, "g/cm3", 3, T1, se=0.01, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", method="soil corer 6.5 cm diameter, 0-15 cm", note=init_note)
add(P, PS, "soil_initial", "SOC", 0.33, "%", 3, T1, se=0.02, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", method="Walkley & Black (1947)", note=init_note)
add(P, PS, "soil_initial", "total_N", 0.32, "mg/g", 3, T1, se=0.02, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", method="micro-Kjeldahl (Bremner & Mulvaney 1982)", note=init_note)
add(P, PS, "soil_initial", "available_P", 1.23, "ug/g", 3, T1, se=0.07, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", method="Olsen extraction",
    note=init_note + " Unit printed 'µg/g' on rendered page; PDF text layer reads 'mg/g' (µ glyph lost).")
add(P, PS, "soil_initial", "texture_class", value_text="Sandy loam", page=3, location=T1, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", note=init_note)
add(P, PS, "soil_initial", "sand", 58.49, "%", 3, T1, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", note=init_note)
add(P, PS, "soil_initial", "silt", 15.21, "%", 3, T1, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", note=init_note)
add(P, PS, "soil_initial", "clay", 26.30, "%", 3, T1, year=2003, depth=(0, 15), treatment="Baseline_2003", treatment_level="baseline", note=init_note)

# ---- End soil (2009, Table 1) — latest soil data reported (after 6 yr) ------
end_note = "Sampled at rice sowing/transplanting 2009 (after 6 years of treatments); latest soil data in paper (2010 soil data 'not presented')."
p09 = {
    "RCT-WCT": dict(pH=(7.39, .08), BD=(1.51, .01), SOC=(0.33, .02), TN=(0.38, .03), P=(1.05, .04), sand=62.62, silt=13.78, clay=23.60),
    "RNT-WCT": dict(pH=(7.42, .07), BD=(1.63, .01), SOC=(0.62, .02), TN=(0.62, .02), P=(1.43, .08), sand=64.61, silt=12.29, clay=23.10),
    "RCT-WNT": dict(pH=(7.26, .10), BD=(1.53, .10), SOC=(0.79, .06), TN=(0.53, .04), P=(1.46, .06), sand=67.19, silt=11.81, clay=21.00),
    "RNT-WNT": dict(pH=(7.37, .04), BD=(2.53, .01), SOC=(0.99, .09), TN=(0.58, .03), P=(1.87, .05), sand=60.47, silt=17.23, clay=22.30),
}
for t, v in p09.items():
    kw = dict(year=2009, depth=(0, 15), treatment=t, treatment_level="full", page=3, location=T1)
    add(P, PS, "soil_end", "pH", v["pH"][0], "-", se=v["pH"][1], note=end_note, **kw)
    add(P, PS, "soil_end", "bulk_density", v["BD"][0], "g/cm3", se=v["BD"][1], method="soil corer 6.5 cm diameter, 0-15 cm",
        note=end_note + (" Printed value 2.53 g/cm3 is physically implausible for a cultivated sandy loam (QAQC C04) - transcribed as printed; likely typo (1.53?). HUMAN REVIEW." if t == "RNT-WNT" else ""), **kw)
    add(P, PS, "soil_end", "SOC", v["SOC"][0], "%", se=v["SOC"][1], method="Walkley & Black (1947); auger, 4 random spots per treatment, composited, <2 mm", note=end_note, **kw)
    add(P, PS, "soil_end", "total_N", v["TN"][0], "mg/g", se=v["TN"][1], method="micro-Kjeldahl", note=end_note, **kw)
    add(P, PS, "soil_end", "available_P", v["P"][0], "ug/g", se=v["P"][1], method="Olsen", note=end_note + " Unit 'µg/g' on rendered page; text layer 'mg/g'.", **kw)
    add(P, PS, "soil_end", "texture_class", value_text="Sandy loam", note=end_note, **kw)
    add(P, PS, "soil_end", "sand", v["sand"], "%", note=end_note, **kw)
    add(P, PS, "soil_end", "silt", v["silt"], "%", note=end_note, **kw)
    add(P, PS, "soil_end", "clay", v["clay"], "%", note=end_note, **kw)

# ---- Crops, cultivars, dates -------------------------------------------------
add(P, PS, "crop", "rotation", value_text="rice (rainy/kharif season) - wheat (post-rainy/rabi season), annual", page=2, location="p.134 Sect 1, 2.1", source_type="text")
add(P, PS, "crop", "cultivar", value_text="PHB-71", crop="rice", page=2, location="p.134 Sect 2.1", source_type="text")
add(P, PS, "crop", "cultivar", value_text="HD 2824", crop="wheat", page=2, location="p.134 Sect 2.1", source_type="text")
for yr, tp, hv in [(2009, "2009-07-16", "2009-10-30"), (2010, "2010-07-19", "2010-11-03")]:
    for t in ["RNT-WCT", "RNT-WNT"]:
        add(P, PS, "crop", "sowing_date", date=f"{yr}-06-20", crop="rice", year=yr, treatment=t, treatment_level="full", page=3, location="p.135 Sect 2.2", source_type="text", value_text="direct sowing with zero-till drill")
    for t in ["RCT-WCT", "RCT-WNT"]:
        add(P, PS, "crop", "nursery_sowing_date", date=f"{yr}-06-20", crop="rice", year=yr, treatment=t, treatment_level="full", page=3, location="p.135 Sect 2.2", source_type="text", value_text="seeds soaked for nursery on 20 June")
        add(P, PS, "crop", "transplanting_date", date=tp, crop="rice", year=yr, treatment=t, treatment_level="full", page=3, location="p.135 Sect 2.2", source_type="text", value_text="transplanted into puddled bed")
    for t in PT:
        add(P, PS, "crop", "harvest_date", date=hv, crop="rice", year=yr, treatment=t, treatment_level="full", page=3, location="p.135 Sect 2.2", source_type="text", value_text="manual harvest")
# rice grain yield: Fig. 8 is vector graphics -> values from pipeline/digitise_figures.py (added at build time)

# ---- Tillage -------------------------------------------------------------------
add(P, PS, "tillage", "tillage_event", value_text="Puddling: repeated tillage, final tilling and planking in standing water, before transplanting", crop="rice", treatment="RCT-WCT;RCT-WNT", treatment_level="full", page=2, location="p.134 Sect 2.1", source_type="text", note="Implement and depth not reported.")
add(P, PS, "tillage", "tillage_event", value_text="No tillage: direct sowing with zero-till drill between standing residues", crop="rice", treatment="RNT-WCT;RNT-WNT", treatment_level="full", page=2, location="p.134 Sect 2.1", source_type="text", date="20 June (2009, 2010)")
add(P, PS, "tillage", "tillage_event", value_text="One ploughing by disk plough + two harrowings by cultivator + planking", crop="wheat", treatment="RCT-WCT;RNT-WCT", treatment_level="full", page=2, location="p.134 Sect 2.1", source_type="text", note="Wheat sowing date not reported.")
add(P, PS, "tillage", "tillage_depth", 30, "cm (approximately)", 2, "p.134 Sect 2.1", "text", crop="wheat", treatment="RCT-WCT;RNT-WCT", treatment_level="full", note="Depth applies to the harrowings 'at approximately 30 cm depth by cultivator' as printed; unusually deep for harrowing (QAQC C04).")
add(P, PS, "tillage", "tillage_event", value_text="No tillage: zero-till drill sowing of wheat", crop="wheat", treatment="RCT-WNT;RNT-WNT", treatment_level="full", page=2, location="p.134 Sect 2.1", source_type="text")

# ---- Residue -----------------------------------------------------------------
add(P, PS, "residue", "residue_management", value_text="Manual harvest leaving 20 cm straw standing; residues left on surface (no tillage)", treatment="no-till phase (RNT rice; WNT wheat)", treatment_level="full", page=2, location="p.134 Sect 2.1", source_type="text", note="Residue mass not reported.")
add(P, PS, "residue", "standing_stubble_height", 20, "cm", 2, "p.134 Sect 2.1", "text", treatment="no-till phase (RNT rice; WNT wheat)", treatment_level="full")
add(P, PS, "residue", "residue_management", value_text="Manual harvest just above soil leaving <5 cm shoot + roots, incorporated by ploughing for next crop", treatment="conventional-till phase (RCT rice; WCT wheat)", treatment_level="full", page=2, location="p.134 Sect 2.1", source_type="text", note="Residue mass not reported; i.e. residue effectively removed.")
add(P, PS, "residue", "standing_stubble_height", 5, "cm", 2, "p.134 Sect 2.1", "text", treatment="conventional-till phase (RCT rice; WCT wheat)", treatment_level="full", value_text="less than 5 cm shoot left")

# ---- Fertiliser (rice crop; wheat fertilisation not reported) -----------------
FN = "Applied to rice in 2009 and 2010 ('this practice was followed every year since start'); wheat fertiliser not reported."
add(P, PS, "fertiliser", "N_rate_total", 150, "kg N/ha", 3, "p.135 Sect 2.2", "text", crop="rice", note=FN)
add(P, PS, "fertiliser", "P_rate_total", 75, "kg P2O5/ha", 3, "p.135 Sect 2.2", "text", crop="rice", note=FN)
add(P, PS, "fertiliser", "K_rate_total", 75, "kg K2O/ha", 3, "p.135 Sect 2.2", "text", crop="rice", note=FN)
add(P, PS, "fertiliser", "N_application", 75, "kg N/ha", 3, "p.135 Sect 2.2", "text", crop="rice", value_text="15:15:15 NPK complex at sowing/transplanting (50% of N, full P and K)", note=FN)
add(P, PS, "fertiliser", "P_application", 75, "kg P2O5/ha", 3, "p.135 Sect 2.2", "text", crop="rice", value_text="15:15:15 NPK complex at sowing/transplanting", note=FN)
add(P, PS, "fertiliser", "K_application", 75, "kg K2O/ha", 3, "p.135 Sect 2.2", "text", crop="rice", value_text="15:15:15 NPK complex at sowing/transplanting", note=FN)
add(P, PS, "fertiliser", "N_application", 37.5, "kg N/ha", 3, "p.135 Sect 2.2", "text", crop="rice", value_text="urea top-dressing at critical tillering", note=FN + " 37.5 = remaining 75 kg N in two equal splits (arithmetic stated in text). Date not reported.")
add(P, PS, "fertiliser", "N_application", 37.5, "kg N/ha", 3, "p.135 Sect 2.2", "text", crop="rice", value_text="urea top-dressing at panicle initiation", note=FN + " Second of the two equal splits of the remaining 75 kg N. Date not reported.")
add(P, PS, "fertiliser", "organic_amendment", value_text="none reported", page=3, location="p.135 Sect 2.2", source_type="text")

# ---- Irrigation ----------------------------------------------------------------
add(P, PS, "irrigation", "irrigation_regime", value_text="Rice: flooded from transplanting/basal dressing until tillering; thereafter moderate moisture maintained by rainfall or supplementary irrigation", crop="rice", page=5, location="p.137 Sect 3.2.1; p.139 Sect 3.2.2", source_type="text", note="No dates, amounts, number of irrigations or method reported; wheat irrigation not reported.")

# =============================================================================
# GHOSH et al. 2017 (Proc. Natl. Acad. Sci. India Sect. B 89:429-440)
# =============================================================================
G = "Ghosh_2017"
SITES_G = {"lowland": "IIPR_Kanpur_Lowland", "upland": "IIPR_Kanpur_Upland"}
for sysname, GS in SITES_G.items():
    add(G, GS, "site", "site_name", value_text=f"Main research farm, ICAR-Indian Institute of Pulses Research, Kanpur, India ({sysname} long-term experiment)", page=2, location="p.430 Soil and Site", source_type="text")
    add(G, GS, "site", "latitude", 26.45, "deg N (printed 26°27'N)", 2, "p.430 Soil and Site", "text",
        note="Converted from degrees-minutes 26°27' = 26.45°. Text layer shows '26270N' (° and ' glyphs lost).")
    add(G, GS, "site", "longitude", 80.2333, "deg E (printed 80°14'E)", 2, "p.430 Soil and Site", "text",
        note="Converted from degrees-minutes 80°14' = 80.2333°. Text layer shows '80140E'.")
    add(G, GS, "site", "elevation", 152.4, "m a.s.l.", 2, "p.430 Soil and Site", "text")
    add(G, GS, "site", "climate_zone", value_text="sub-humid tropical", page=2, location="p.430 Soil and Site", source_type="text")
    add(G, GS, "site", "annual_rainfall", 722, "mm", 2, "p.430 Soil and Site", "text")
    add(G, GS, "site", "mean_annual_Tmax", 33.0, "degC", 2, "p.430 Soil and Site", "text")
    add(G, GS, "site", "mean_annual_Tmin", 20.0, "degC", 2, "p.430 Soil and Site", "text")
    add(G, GS, "site", "soil_classification", value_text="Typic Ustochrept (Inceptisol), sandy-loam texture", page=2, location="p.430 Soil and Site", source_type="text")
    add(G, GS, "site", "experiment_period", value_text="Initiated rainy season (July) 2003; soils sampled after last crop of the cycle, 8 years (2003-2011)", page=2, location="p.430", source_type="text")
    add(G, GS, "site", "experimental_design", value_text="Split plot, 3 replications; 4 cropping systems (main plot) x 3 nutrient managements (subplot); paper reports 2 of the 4 systems", page=2, location="p.430 Experimental Design", source_type="text")
    add(G, GS, "soil_initial", "SOC", 2.8, "g/kg", 2, "p.430 Soil and Site", "text", year=2003, treatment="Baseline_2003", treatment_level="baseline",
        note="Initial SOC 'at the initiation of the experiment' for both upland and lowland. Depth and method not stated (HUMAN REVIEW). No other initial soil property reported.")
    add(G, GS, "soil_initial", "texture_class", value_text="sandy loam", page=2, location="p.430 Soil and Site", source_type="text", treatment="Baseline_2003", treatment_level="baseline", note="Class only; sand/silt/clay %, BD, pH, FC, WP, Ksat not reported.")

# Treatments
GT = {
    "lowland": ["RW", "RWRC"], "upland": ["MW", "MWMC"],
}
GROT = {"RW": "rice-wheat (annual)", "RWRC": "rice-wheat-rice-chickpea (2-yr; chickpea in place of wheat in alternate years)",
        "MW": "maize-wheat (annual)", "MWMC": "maize-wheat-maize-chickpea (2-yr; chickpea in place of wheat in alternate years)"}
GNUT = {"CT": "control (no fertiliser, no organics)",
        "RDF": "recommended dose of fertiliser (NPKSZnB, inorganic)",
        "ORG": "organic: all crop residues incorporated + biofertilisers + FYM 5 Mg/ha"}
for sysname, rots in GT.items():
    for r in rots:
        for n, nd in GNUT.items():
            add(G, SITES_G[sysname], "treatment", "treatment_definition", value_text=f"{GROT[r]} x {nd}", page=2, location="p.430 Experimental Design", source_type="text", treatment=f"{r}-{n}", treatment_level="full")

# Table 1 agronomic practices
G_T1 = "p.431 Table 1"
t1rows = [
    # sys, crop, cultivar, seed_rate, spacing, season, npk, timing, n_irr
    ("lowland", "rice", "Pant Dhan 12", "40", "20 x 20", "June (week 2) - October (week 4)", (120, 60, 40), "1/3 N + P + K basal; 1/3 N at 25 DAT; 1/3 N at 45 DAT", "8-10"),
    ("lowland", "wheat", "PBW 343", "100", "22.5 cont.", "November (week 3) - March (week 3)", (120, 60, 40), "1/3 N + P + K basal; 1/3 N at 21 DAS; 1/3 N at 45 DAS", "5"),
    ("lowland", "chickpea", "KWR 108", "70", "30 x 10", "April (week 1) - June (week 1)", (20, 60, 40), "N + P + K at basal", "2"),
    ("upland", "maize", "Azad Uttam", "18-20", "50 x 20", "June (week 3) - October (week 3)", (120, 60, 40), "1/3 N + P + K basal; 1/3 N at 25 DAS; 1/3 N at 45 DAS", "2"),
    ("upland", "wheat", "PBW 343", "100", "22.5 cont.", "November (week 3) - March (week 3)", (120, 60, 40), "1/3 N + P + K basal; 1/3 N at 21 DAS; 1/3 N at 45 DAS", "5"),
    ("upland", "chickpea", "DCP-92-3", "70", "30 x 10", "April (week 1) - June (week 1)", (20, 60, 40), "N + P + K at basal", "2"),
]
for sysname, crop, cv, sr, sp, season, npk, timing, nirr in t1rows:
    GS = SITES_G[sysname]
    rdf = "RDF treatments (rates in Table 1 are the recommended dose)"
    add(G, GS, "crop", "cultivar", value_text=cv, crop=crop, page=3, location=G_T1)
    add(G, GS, "crop", "seed_rate", value_text=sr, unit="kg/ha", crop=crop, page=3, location=G_T1)
    add(G, GS, "crop", "spacing", value_text=sp, unit="cm", crop=crop, page=3, location=G_T1)
    note_season = "'Crop season (seed to seed)'; figure in parenthesis = week of month. Exact sowing/harvest dates not reported."
    if crop == "chickpea":
        note_season += " April-June for a winter (rabi) pulse that replaces wheat is agronomically implausible and overlaps the June rice/maize sowing - HUMAN REVIEW (QAQC C15)."
    add(G, GS, "crop", "crop_season_seed_to_seed", value_text=season, crop=crop, page=3, location=G_T1, note=note_season)
    add(G, GS, "fertiliser", "N_rate_total", npk[0], "kg N/ha", 3, G_T1, crop=crop, treatment=rdf, treatment_level="full", value_text="urea")
    add(G, GS, "fertiliser", "P_rate_total", npk[1], "kg P2O5/ha", 3, G_T1, crop=crop, treatment=rdf, treatment_level="full", value_text="diammonium phosphate", note="Table header says N-P-K; methods state P applied as P2O5 and K as K2O (p.430).")
    add(G, GS, "fertiliser", "K_rate_total", npk[2], "kg K2O/ha", 3, G_T1, crop=crop, treatment=rdf, treatment_level="full", value_text="muriate of potash")
    add(G, GS, "fertiliser", "fertiliser_timing", value_text=timing, crop=crop, treatment=rdf, treatment_level="full", page=3, location=G_T1)
    add(G, GS, "irrigation", "number_of_irrigations", value_text=nirr, unit="count per crop", crop=crop, page=3, location=G_T1,
        note="Need-based irrigation; averages of 4 years (Table 1 footnote b). Amount per irrigation, dates and method not reported.")

for sysname in SITES_G:
    GS = SITES_G[sysname]
    add(G, GS, "fertiliser", "S_rate", 20, "kg S/ha", 2, "p.430", "text", value_text="gypsum", treatment="RDF", treatment_level="full", note="Frequency/timing not stated.")
    add(G, GS, "fertiliser", "Zn_rate", 25, "kg ZnSO4/ha", 2, "p.430", "text", value_text="zinc sulphate", treatment="RDF", treatment_level="full", note="Rate printed as 'zinc as ZnSO4 at 25 kg ha-1' (product basis). Frequency not stated.")
    add(G, GS, "fertiliser", "B_rate", 10, "kg borax/ha", 3, "p.431", "text", value_text="borax", treatment="RDF", treatment_level="full", note="Frequency not stated.")
    add(G, GS, "organic", "FYM_rate", 5, "Mg/ha", 3, "p.431", "text", treatment="ORG", treatment_level="full", value_text="well-decomposed FYM spread uniformly well in advance of sowing of rainy-season crops (annual)", note="Fresh vs dry weight basis not stated.")
    add(G, GS, "organic", "FYM_N_supplied", 28, "kg N/ha", 3, "p.431", "text", treatment="ORG", treatment_level="full", note="'approximately'")
    add(G, GS, "organic", "FYM_P_supplied", 9, "kg P/ha", 3, "p.431", "text", treatment="ORG", treatment_level="full", note="'approximately'")
    add(G, GS, "organic", "FYM_K_supplied", 26, "kg K/ha", 3, "p.431", "text", treatment="ORG", treatment_level="full", note="'approximately'")
    add(G, GS, "organic", "FYM_C_supplied", 448, "kg C/ha", 3, "p.431", "text", treatment="ORG", treatment_level="full", note="'approximately', per application.")
    add(G, GS, "organic", "biofertiliser", value_text="Azotobacter (cereals), Rhizobium (pulses), PSB Bacillus polymyxa; seed treatment 20 g/kg seed", treatment="ORG", treatment_level="full", page=3, location="p.431", source_type="text")
    add(G, GS, "residue", "residue_management", value_text="Full crop residue of all component crops chopped with a rotary machine, spread and mixed into soil before sowing of next crop", treatment="ORG", treatment_level="full", page=3, location="p.431", source_type="text")
    add(G, GS, "residue", "residue_management", value_text="not reported (residue fate under CT and RDF not stated; presumably removed)", treatment="CT;RDF", treatment_level="full", page=3, location="p.431", source_type="text", note="ASSUMPTION A-G3 needed for modelling: residue removed.")
    add(G, GS, "tillage", "tillage_event", value_text="Rotary machine used to chop and mix residues into soil before each crop (ORG only)", treatment="ORG", treatment_level="full", page=3, location="p.431", source_type="text", note="Depth/implement for seedbed preparation not reported for any crop.")
add(G, SITES_G["lowland"], "tillage", "tillage_event", value_text="Puddled (lowland) rice", crop="rice", page=5, location="p.433 Results", source_type="text", note="Only mentioned in discussion ('lowland puddled rice-based system'); implement, depth, timing not reported.")

# Table 2 annual nutrient input and cumulative C input
G_T2 = "p.432 Table 2"
t2 = [
    ("lowland", "RW", "RDF", 240.0, 52.4, 43.7, 20.0, 4.2, None, None, None),
    ("lowland", "RW", "ORG", 103.6, 25.9, 142.5, 24.4, 0.29, 6.5, 36.8, 43.3),
    ("lowland", "RWRC", "RDF", 190.0, 52.4, 43.7, 20.0, 4.2, None, None, None),
    ("lowland", "RWRC", "ORG", 107.0, 26.8, 146.0, 28.2, 0.40, 6.5, 43.0, 49.5),
    ("upland", "MW", "RDF", 240, 52.4, 43.7, 20, 4.20, None, None, None),
    ("upland", "MW", "ORG", 91.6, 18.9, 122.3, 10.8, 0.42, 6.5, 36.2, 42.7),
    ("upland", "MWMC", "RDF", 190, 52.4, 43.7, 20, 4.20, None, None, None),
    ("upland", "MWMC", "ORG", 109.9, 22.3, 142.5, 16.1, 0.50, 6.5, 43.8, 50.31),
]
for sysname, rot, nm, N, Pp, K, S, Zn, cf, cr, ct in t2:
    GS = SITES_G[sysname]; tr = f"{rot}-{nm}"
    kw = dict(treatment=tr, treatment_level="full", page=4, location=G_T2, note="Annual mean of 2009-10 and 2010-11 (Table 2 footnote). Elemental basis (P, K).")
    for var, val in [("annual_N_input", N), ("annual_P_input", Pp), ("annual_K_input", K), ("annual_S_input", S), ("annual_Zn_input", Zn)]:
        add(G, GS, "fertiliser", var, val, "kg/ha/yr", **kw)
    if cf is not None:
        kw2 = dict(treatment=tr, treatment_level="full", page=4, location=G_T2, note="Cumulative over 8 years (2003-2011); crop residue = aboveground residue.")
        add(G, GS, "organic", "cumulative_C_input_FYM", cf, "Mg C/ha", **kw2)
        add(G, GS, "residue", "cumulative_C_input_residue", cr, "Mg C/ha", **kw2)
        add(G, GS, "organic", "cumulative_C_input_total", ct, "Mg C/ha", **kw2)
    if nm == "RDF":
        pass
for sysname, rots in GT.items():
    for r in rots:
        add(G, SITES_G[sysname], "fertiliser", "annual_nutrient_input", value_text="none (dash in Table 2)", treatment=f"{r}-CT", treatment_level="full", page=4, location=G_T2)

# Tables 3 (lowland) and 4 (upland): C fractions and TOC
UNIT_G = "not stated"
NOTE_G = ("Table gives no unit. Fractions sum to TOC and Cfrac1+2 / Cfrac3+4 equal the active/passive pools plotted in Fig. 2 "
          "in 'Mg C ha-1' -> values are most likely stocks per 20-cm layer (Mg C/ha); they cannot be g/kg concentrations given "
          "initial SOC 2.8 g/kg (QAQC C10, C13). HUMAN REVIEW: confirm unit with authors. Marginal means (treatment_level).")
G_T3 = "p.433 Table 3"; G_T4 = "p.434 Table 4"
tab3 = {  # depth: {treatment: (c1,c2,c3,c4,toc)}
    (0, 20): {"RW": (3.59, 2.98, 5.48, 5.24, 17.29), "RWRC": (4.85, 3.41, 5.37, 4.79, 18.42),
              "CT": (3.58, 2.53, 5.14, 4.83, 16.08), "RDF": (4.33, 3.46, 5.32, 4.98, 18.09), "ORG": (4.94, 3.60, 5.79, 5.24, 19.57)},
    (20, 40): {"RW": (3.89, 3.05, 4.86, 2.93, 14.73), "RWRC": (4.08, 3.05, 4.55, 2.79, 14.47),
               "CT": (3.07, 2.81, 4.62, 2.88, 13.38), "RDF": (4.75, 3.22, 4.62, 2.91, 15.50), "ORG": (5.14, 3.12, 4.68, 2.8, 15.74)},
    (40, 60): {"RW": (1.53, 1.5, 1.43, 1.88, 6.34), "RWRC": (1.45, 1.49, 1.54, 1.82, 6.30),
               "CT": (1.54, 1.55, 1.44, 1.76, 6.29), "RDF": (1.55, 1.45, 1.47, 1.86, 6.33), "ORG": (1.38, 1.49, 1.55, 2.01, 6.43)},
}
tab4 = {
    (0, 20): {"MW": (5.37, 3.09, 2.78, 3.45, 14.69), "MWMC": (6.32, 3.49, 3.09, 3.77, 16.67),
              "CT": (4.36, 2.97, 2.64, 3.35, 13.32), "RDF": (6.18, 3.27, 2.97, 3.57, 15.99), "ORG": (6.98, 3.63, 3.21, 3.91, 17.73)},
    (20, 40): {"MW": (3.61, 1.4, 3.37, 2.8, 11.18), "MWMC": (3.55, 1.54, 2.84, 2.85, 10.78),
               "CT": (3.28, 1.32, 2.94, 2.88, 10.42), "RDF": (3.59, 1.69, 3.18, 2.71, 11.17), "ORG": (3.88, 1.56, 3.19, 2.9, 11.53)},
    (40, 60): {"MW": (1.65, 1.88, 1.02, 1.50, 6.05), "MWMC": (1.54, 2.08, 0.99, 1.52, 6.13),
               "CT": (1.59, 1.43, 0.89, 1.39, 5.3), "RDF": (1.49, 2.34, 1.1, 1.44, 6.37), "ORG": (1.70, 2.18, 1.03, 1.69, 6.6)},
}
GMETH = "TOC = Walkley-Black oxidisable C x 1.33; fractions by modified W-B (Chan et al. 2001) with 12/18/24 N H2SO4; post-hole auger, 4 spots/plot, after harvest of last crop (2011)"
for (tab, loc, pg, GS) in [(tab3, G_T3, 5, SITES_G["lowland"]), (tab4, G_T4, 6, SITES_G["upland"])]:
    for depth, rows in tab.items():
        for tr, vals in rows.items():
            for var, val in zip(["Cfrac1_very_labile", "Cfrac2_labile", "Cfrac3_less_labile", "Cfrac4_non_labile", "TOC"], vals):
                add(G, GS, "soil_end", var, val, UNIT_G, pg, loc, treatment=tr + " [marginal mean]", treatment_level="marginal_mean",
                    year=2011, depth=depth, method=GMETH, note=NOTE_G)
for GS in SITES_G.values():
    add(G, GS, "soil_end", "sampled_depth_not_reported", value_text="0.6-0.8 m layer sampled (methods) but not reported in Tables 3-4", depth=(60, 80), year=2011, page=3, location="p.431 Soil Sampling", source_type="text")
    add(G, GS, "soil_end", "bulk_density", value_text="not reported (although pools are expressed in Mg C/ha in Fig. 2)", year=2011, page=8, location="p.436 Fig. 2", source_type="caption")

# =============================================================================
# SARKAR & KAR 2011 (J. Crop Improvement 25:262-290)
# =============================================================================
S = "Sarkar_2011"
SS = "IIT_Kharagpur"
add(S, SS, "site", "site_name", value_text="Experimental farm, Agricultural & Food Engineering Dept., IIT Kharagpur, West Bengal, India", page=4, location="p.265 Experimental Site", source_type="text")
add(S, SS, "site", "latitude", 22.3167, "deg N (printed 22°19'N)", 4, "p.265 Experimental Site", "text", note="Converted from 22°19' = 22.3167°.")
add(S, SS, "site", "longitude", 87.3167, "deg E (printed 87°19'E)", 4, "p.265 Experimental Site", "text", note="Converted from 87°19' = 87.3167°.")
add(S, SS, "site", "elevation", 48, "m a.s.l.", 4, "p.265 Experimental Site", "text")
add(S, SS, "site", "climate_zone", value_text="subhumid, subtropical (red and laterite agroclimatic zone of West Bengal)", page=4, location="p.265", source_type="text")
add(S, SS, "site", "annual_rainfall", 1200, "mm", 4, "p.265", "text", note="Average; 70-75% in monsoon months June-October. Daily rainfall 2001-2003 only in Fig. 1 (not digitised).")
add(S, SS, "site", "mean_temperature_range", value_text="21-32 (max 47 in April-May)", unit="degC", page=4, location="p.265", source_type="text")
add(S, SS, "site", "soil_classification", value_text="Haplustalf; acid lateritic sandy loam (old alluvium laterite)", page=4, location="p.265", source_type="text")
add(S, SS, "site", "basic_infiltration_rate", 6.0, "mm/hr", 4, "p.265", "text")
add(S, SS, "site", "experiment_period", value_text="June 2001 - October 2003 (3 rice seasons 2001-2003; 2 wheat seasons 2001-02, 2002-03)", page=4, location="p.265-266", source_type="text")
add(S, SS, "site", "experimental_design", value_text="Split-split plot; min 3, max 8 replications; half of land DR-W-F, half TR-W-F", page=5, location="p.266", source_type="text")

# Treatments
ST = {
    "TR-W-F": "transplanted rice - wheat - fallow",
    "DR-W-F": "direct-seeded rice - wheat - fallow",
    "T1": "intensive puddling, tractor-drawn rotavator (TR)",
    "T2": "less intensive puddling, power tiller (TR)",
    "T3": "intensive dry tillage, tractor-drawn cultivator + disc harrow, up to 15 cm (DR)",
    "T4": "less intensive dry tillage, tractor-drawn cultivator, up to 7.5 cm (DR)",
    "t1": "wheat: cultivator + disc harrow, up to 15 cm",
    "t0": "wheat: cultivator, up to 7.5 cm",
    "r0w0": "no residue", "r1w0": "rice residue (4 t/ha to wheat)", "r0w1": "wheat residue (4 t/ha to rice)", "r1w1": "rice + wheat residues",
    "N0..N120": "fertiliser N 0, 40, 60, 80, 100, 120 kg N/ha (urea)",
}
for t, d in ST.items():
    add(S, SS, "treatment", "treatment_factor_level", value_text=d, treatment=t, treatment_level="factor_level", page=5, location="p.266-267", source_type="text")

# Initial soil Table 1
S_T1 = "p.266 Table 1"
inote = "Soil properties of the experimental farm (pre-experiment, June 2001 per p.274 'at start ... June 2001')."
tab1 = {
    "pH": ([5.5, 5.6, 5.8], "-", "glass electrode, water"),
    "SOC": ([0.36, 0.32, 0.22], "%", "Walkley-Black (organic carbon)"),
    "clay": ([14.3, 21.0, 27.3], "%", ""),
    "silt": ([26.2, 19.3, 20.2], "%", ""),
    "sand": ([59.5, 59.7, 52.5], "%", ""),
    "bulk_density": ([1.62, 1.56, 1.59], "Mg/m", "Blake (1965)"),
    "Ksat": ([9.82, 6.74, 0.91], "cm/day", "laboratory permeameter (Klute 1965)"),
    "CEC": ([8.1, 9.2, 9.6], "cmol/kg", "neutral normal ammonium acetate"),
    "total_N": ([0.04, 0.05, 0.06], "g/kg", ""),
}
for var, (vals, unit, meth) in tab1.items():
    for d, v in zip([(0, 15), (15, 30), (30, 45)], vals):
        n = inote
        if var == "bulk_density":
            n += " Unit printed 'Mg/m' (superscript 3 missing) - normalised to Mg/m3 in QAQC."
        if var == "total_N":
            n += " 0.04 g/kg gives C:N ~90 with OC 3.6 g/kg - unit probably % (0.04% = 0.4 g/kg) (QAQC C08). HUMAN REVIEW."
        add(S, SS, "soil_initial", var, v, unit, 5, S_T1, depth=d, year=2001, treatment="Baseline_2001", treatment_level="baseline", method=meth, note=n)
for d, v, at in zip([(0, 15), (15, 30), (30, 45)], [9.8, 12.9, 14.0], ["2.54", "7.62", "12.7"]):
    add(S, SS, "soil_initial", "soil_strength", v, "kg/cm2", 5, S_T1, depth=d, year=2001, treatment="Baseline_2001", treatment_level="baseline",
        method=f"cone penetrometer, measured at {at} cm depth", note=inote + f" Measured at {at} cm, not over the full layer.")
add(S, SS, "soil_initial", "texture_class", value_text="sandy loam", page=4, location="p.265", source_type="text", treatment="Baseline_2001", treatment_level="baseline")

# Crops
add(S, SS, "crop", "rotation", value_text="rice (monsoon, June-October) - wheat (dry winter, November-April) - fallow", page=4, location="p.265-266", source_type="text")
add(S, SS, "crop", "cultivar", value_text="IR36", crop="rice", page=4, location="p.265", source_type="text")
add(S, SS, "crop", "cultivar", value_text="Sonalika", crop="wheat", page=4, location="p.265", source_type="text")
add(S, SS, "crop", "crop_establishment", value_text="DR: direct seeded in rows 20 cm apart (E-W); TR: 21-day-old nursery seedlings transplanted in hills", crop="rice", page=5, location="p.266", source_type="text")
add(S, SS, "crop", "sowing_window", value_text="June (onset of monsoon), 2001-2003", crop="rice", page=5, location="p.266", source_type="text", note="Exact dates not reported.")
add(S, SS, "crop", "harvest_window", value_text="October", crop="rice", page=4, location="p.265", source_type="text", note="Monsoon season June to October; exact dates not reported.")
add(S, SS, "crop", "sowing_window", value_text="November (after rice harvest)", crop="wheat", page=6, location="p.267", source_type="text", note="Exact dates not reported.")
add(S, SS, "crop", "harvest_window", value_text="April (wheat grown November to April)", crop="wheat", page=5, location="p.266", source_type="text", note="Exact dates not reported.")
add(S, SS, "crop", "harvest_method", value_text="cut with sharp knife just above ground from 1 m2 at maturity", page=6, location="p.267", source_type="text")

# Tillage
for code, crop, sysn, txt, depth_cm in [
    ("T1", "rice", "TR-W-F", "Intensive puddling (wet tillage) with tractor-drawn rotavator; June", None),
    ("T2", "rice", "TR-W-F", "Less intensive puddling with power tiller; June", None),
    ("T3", "rice", "DR-W-F", "Intensive dry tillage: tractor-drawn cultivator followed by disc harrow; June", 15),
    ("T4", "rice", "DR-W-F", "Less intensive dry tillage: tractor-drawn cultivator; June", 7.5),
    ("t1", "wheat", "TR-W-F;DR-W-F", "Cultivator + disc harrow; November", 15),
    ("t0", "wheat", "TR-W-F;DR-W-F", "Cultivator; November", 7.5),
]:
    pg = 5 if crop == "rice" else 6
    add(S, SS, "tillage", "tillage_event", value_text=txt, crop=crop, treatment=f"{sysn}:{code}", treatment_level="factor_level", page=pg, location="p.266-267", source_type="text",
        note="Puddling depth not reported." if depth_cm is None else "")
    if depth_cm is not None:
        add(S, SS, "tillage", "tillage_depth", depth_cm, "cm (up to)", pg, "p.266-267", "text", crop=crop, treatment=f"{sysn}:{code}", treatment_level="factor_level")

# Fertiliser
add(S, SS, "fertiliser", "P_rate_total", 50, "kg P2O5/ha", 5, "p.266-267 (sentence spans pages)", "text", crop="rice", value_text="single super phosphate, after tillage at land preparation")
add(S, SS, "fertiliser", "K_rate_total", 50, "kg K2O/ha", 5, "p.266-267 (sentence spans pages)", "text", crop="rice", value_text="muriate of potash, after tillage at land preparation")
add(S, SS, "fertiliser", "P_rate_total", 50, "kg P2O5/ha", 5, "p.266-267 (sentence spans pages)", "text", crop="wheat", value_text="single super phosphate (inferred)",
    note="Text: 'Rice crop residue was applied and land was leveled after application of P and K, similarly as described in the case of rice' - wheat P/K rate inferred to equal rice rate (ASSUMPTION A-S2).")
add(S, SS, "fertiliser", "K_rate_total", 50, "kg K2O/ha", 5, "p.266-267 (sentence spans pages)", "text", crop="wheat", value_text="muriate of potash (inferred)", note="See ASSUMPTION A-S2.")
for n in [0, 40, 60, 80, 100, 120]:
    add(S, SS, "fertiliser", "N_rate_total", n, "kg N/ha", 6, "p.267", "text", crop="rice;wheat", treatment=f"N{n}", treatment_level="factor_level",
        value_text="urea, two equal splits: rice at active tillering and booting; wheat at crown root initiation and 'panicle initiation'", note="Split dates not reported.")
# Residue
add(S, SS, "residue", "residue_rate", 4, "t/ha", 6, "p.267", "text", crop="rice", treatment="r0w1;r1w1", treatment_level="factor_level",
    value_text="chopped wheat straw incorporated at land preparation for rice (2002, 2003 only)", note="Dry/fresh basis not stated. No residue treatment for rice in 2001.")
add(S, SS, "residue", "residue_rate", 4, "t/ha", 6, "p.267", "text", crop="wheat", treatment="r1w0;r1w1", treatment_level="factor_level",
    value_text="rice straw incorporated at land preparation for wheat", note="Dry/fresh basis not stated. p.270 says rice residue applied 'in November of 2002 and 2003' while Table 7 shows a rice-residue effect in 2001-02 - timing inconsistency (QAQC C12).")
add(S, SS, "residue", "residue_rate", 0, "t/ha", 6, "p.267", "text", treatment="r0w0", treatment_level="factor_level", value_text="no residue")
# Irrigation
add(S, SS, "irrigation", "irrigation_amount_per_event", 6, "cm", 6, "p.267", "text", crop="wheat", value_text="irrigation scheduled at IW/CPE ratio 1.0",
    note="Number of irrigations, dates and method not reported.")
add(S, SS, "irrigation", "irrigation_regime", value_text="rainfed (no irrigation reported)", crop="rice", page=25, location="p.286 Conclusions; p.284", source_type="text", note="'rainfed rice crop'; puddled TR fields kept wet by rainfall.")

# End soil: Table 2 SOC (Oct 2003)
S_T2 = "p.271 Table 2"
snote = ("SOC at end of experiment (Oct 2003); marginal mean over the other factors. Depth NOT stated in Table 2 although 0-15, 15-30, 30-45 cm "
         "were sampled (p.267) - HUMAN REVIEW (likely 0-15 cm).")
for sysn, rows in {
    "TR-W-F": {"T1": 3.41, "T2": 3.57, "r0w0": 3.14, "r0w1": 3.63, "r1w0": 3.51, "r1w1": 3.67,
               "N0": 3.16, "N40": 3.20, "N60": 3.40, "N80": 3.48, "N100": 3.78, "N120": 3.92},
    "DR-W-F": {"T3": 3.90, "T4": 3.96, "r0w0": 3.28, "r0w1": 4.17, "r1w0": 4.00, "r1w1": 4.27,
               "N0": 3.70, "N40": 3.79, "N60": 3.87, "N80": 3.98, "N100": 4.08, "N120": 4.16},
}.items():
    for tr, v in rows.items():
        add(S, SS, "soil_end", "SOC", v, "g/kg", 10, S_T2, treatment=f"{sysn}:{tr} [marginal mean]", treatment_level="marginal_mean",
            year=2003, date="2003-10", method="modified Walkley-Black (1934)", note=snote)

# End soil: Table 3 (TR) and Table 4 (DR) BD & Ksat after rice harvest 2003
tab34 = {
    ("TR-W-F", "p.275 Table 3", 14): {
        "T1": {"r0w0": [(1.69, 7.81), (1.73, 6.68), (1.75, 1.28)], "r0w1": [(1.66, 7.85), (1.72, 6.70), (1.72, 1.26)],
               "r1w0": [(1.65, 7.82), (1.71, 6.72), (1.73, 1.32)], "r1w1": [(1.63, 6.48), (1.72, 6.65), (1.73, 1.12)]},
        "T2": {"r0w0": [(1.68, 8.24), (1.70, 6.89), (1.71, 1.40)], "r0w1": [(1.66, 8.02), (1.7, 6.94), (1.69, 1.30)],
               "r1w0": [(1.67, 8.15), (1.71, 6.90), (1.72, 1.42)], "r1w1": [(1.66, 7.96), (1.72, 6.82), (1.69, 1.25)]}},
    ("DR-W-F", "p.276 Table 4", 15): {
        "T3": {"r0w0": [(1.79, 10.35), (1.78, 6.72), (1.62, 2.85)], "r0w1": [(1.75, 9.64), (1.72, 6.72), (1.63, 2.26)],
               "r1w0": [(1.79, 9.85), (1.78, 6.85), (1.62, 2.3)], "r1w1": [(1.75, 8.92), (1.72, 6.71), (1.63, 2.36)]},
        "T4": {"r0w0": [(1.79, 13.44), (1.78, 7.95), (1.62, 3.42)], "r0w1": [(1.75, 12.89), (1.72, 8.24), (1.63, 3.55)],
               "r1w0": [(1.79, 12.76), (1.78, 8.36), (1.62, 3.21)], "r1w1": [(1.75, 10.68), (1.72, 6.62), (1.63, 1.57)]}},
}
for (sysn, loc, pg), tills in tab34.items():
    for till, res in tills.items():
        for r, layers in res.items():
            for d, (bd, ks) in zip([(0, 15), (15, 30), (30, 45)], layers):
                kw = dict(treatment=f"{sysn}:{till}x{r} [mean over N]", treatment_level="marginal_mean", year=2003,
                          depth=d, page=pg, location=loc, note="Measured after harvest of rice crop 2003 (end of experiment).")
                add(S, SS, "soil_end", "bulk_density", bd, "Mg/m3", method="Blake (1965)", **kw)
                add(S, SS, "soil_end", "Ksat", ks, "cm/day", method="laboratory permeameter (Klute 1965)", **kw)

# Table 5: after wheat harvest 2002-03 (intermediate state; category soil_intermediate)
S_T5 = "p.277 Table 5"
tab5 = {  # wheat tillage: residue: [(BD_T, BD_D, K_T, K_D) for 3 layers]
    "t0": {"r0w0": [(1.68, 1.66, 12.82, 13.52), (1.69, 1.69, 7.52, 7.64), (1.61, 1.60, 2.85, 2.98)],
           "r0w1": [(1.66, 1.64, 12.90, 13.82), (1.70, 1.69, 7.57, 7.84), (1.59, 1.61, 3.20, 3.27)],
           "r1w0": [(1.66, 1.63, 12.95, 13.89), (1.70, 1.69, 7.96, 8.12), (1.60, 1.59, 3.20, 3.18)],
           "r1w1": [(1.65, 1.62, 13.18, 14.10), (1.69, 1.67, 6.44, 6.32), (1.59, 1.60, 1.85, 1.24)]},
    "t1": {"r0w0": [(1.67, 1.65, 12.51, 12.40), (1.69, 1.61, 7.44, 7.31), (1.60, 1.59, 1.26, 1.26)],
           "r0w1": [(1.66, 1.64, 12.70, 12.50), (1.69, 1.68, 6.62, 6.85), (1.60, 1.60, 2.15, 1.95)],
           "r1w0": [(1.65, 1.64, 12.82, 12.62), (1.70, 1.69, 6.65, 6.92), (1.61, 1.59, 2.60, 2.58)],
           "r1w1": [(1.65, 1.63, 12.96, 12.80), (1.70, 1.68, 7.14, 7.24), (1.60, 1.61, 2.50, 2.54)]},
}
for till, res in tab5.items():
    for r, layers in res.items():
        for d, (bt, bdd, kt, kd) in zip([(0, 15), (15, 30), (30, 45)], layers):
            for sysn, bd, ks in [("TR-W-F", bt, kt), ("DR-W-F", bdd, kd)]:
                kw = dict(treatment=f"{sysn}:wheat {till}x{r} [mean over rice tillage & N]", treatment_level="marginal_mean",
                          year="2002-03", depth=d, page=16, location=S_T5, crop="wheat",
                          note="At harvest of wheat 2002-03 (intermediate, not end-of-experiment). Column T = wheat after transplanted rice, D = after direct-seeded rice.")
                add(S, SS, "soil_intermediate", "bulk_density", bd, "Mg/m3", **kw)
                add(S, SS, "soil_intermediate", "Ksat", ks, "cm/day", **kw)

# Yields Tables 6A, 6B (rice), 7, 8 (wheat)
y6a = {"T1": (3983, 4069, 4422), "T2": (3914, 3871, 4261), "r0w0": (None, 3778, 4162), "r0w1": (None, 4038, 4401),
       "r1w0": (None, 3919, 4253), "r1w1": (None, 4146, 4549)}
y6b = {"T3": (2022, 2128, 2273), "T4": (1688, 1455, 1443), "r0w0": (None, 1496, 1676), "r0w1": (None, 1839, 1882),
       "r1w0": (None, 1770, 1799), "r1w1": (None, 2061, 2075)}
for sysn, tab, loc in [("TR-W-F", y6a, "p.283 Table 6A"), ("DR-W-F", y6b, "p.283 Table 6B")]:
    for tr, vals in tab.items():
        for yr, v in zip([2001, 2002, 2003], vals):
            if v is None:
                continue
            add(S, SS, "crop", "grain_yield", v, "kg/ha", 22, loc, crop="rice", year=yr, treatment=f"{sysn}:{tr} [marginal mean]", treatment_level="marginal_mean",
                note="Marginal mean; yields reported 'under average rate of inorganic N application' (p.268). No residue treatment in 2001.")
y7 = {"T1xt0": (1450, 1383), "T1xt1": (1698, 1592), "T2xt0": (1353, 1366), "T2xt1": (1554, 1543)}
y7r = {"2001-02": {"r0": 1398, "r1": 1629}, "2002-03": {"r0w0": 1419, "r0w1": 1456, "r1w0": 1481, "r1w1": 1527}}
y8 = {"T3xt0": (1705, 1680), "T3xt1": (1885, 1932), "T4xt0": (1556, 1589), "T4xt1": (1779, 1696)}
y8r = {"2001-02": {"r0": 1670, "r1": 1793}, "2002-03": {"r0w0": 1679, "r0w1": 1709, "r1w0": 1721, "r1w1": 1788}}
for sysn, ty, tr_, loc, pg in [("TR-W-F", y7, y7r, "p.284 Table 7", 23), ("DR-W-F", y8, y8r, "p.285 Table 8", 24)]:
    for tr, vals in ty.items():
        for yr, v in zip(["2001-02", "2002-03"], vals):
            add(S, SS, "crop", "grain_yield", v, "kg/ha", pg, loc, crop="wheat", year=yr, treatment=f"{sysn}:{tr} [marginal mean]", treatment_level="marginal_mean")
    for yr, rr in tr_.items():
        for tr, v in rr.items():
            add(S, SS, "crop", "grain_yield", v, "kg/ha", pg, loc, crop="wheat", year=yr, treatment=f"{sysn}:{tr} [marginal mean]", treatment_level="marginal_mean",
                note="In 2001-02 only rice-residue levels r0/r1 existed; 2002-03 has 4 residue combinations. (Text layer interleaves these two columns.)")

# Final infiltration rates (text values) - not DayCent inputs, kept for QAQC cross-checks
for tr, v, pg in [("TR-W-F:T1xr0w0", 2.0, 19), ("TR-W-F:T2xr1w1", 4.0, 19), ("DR-W-F:T3 (mean)", 5.0, 20), ("DR-W-F:T4 (mean)", 6.0, 20)]:
    add(S, SS, "soil_end", "infiltration_rate_300min", v, "mm/hr", pg, f"p.{261+pg} text", "text", treatment=tr, treatment_level="marginal_mean", year=2003)


def main():
    out = os.path.join(os.path.dirname(__file__), "verified_records.csv")
    counters = {}
    for r in R:
        k = r["paper"]
        counters[k] = counters.get(k, 0) + 1
        r["record_id"] = f"{k.split('_')[0][:3].upper()}-{counters[k]:04d}"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in R:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in FIELDS})
    print(f"wrote {len(R)} records -> {out}")
    for k, v in counters.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
