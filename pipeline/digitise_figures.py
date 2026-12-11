"""
Step 3 - Digitise figure-only values from PDF vector graphics.

Pandey et al. (2012) report rice grain yield only as a bar chart (Fig. 8, PDF
page 10). The chart is vector graphics, so bar tops and error-bar caps can be read
exactly from the drawing commands instead of estimated from pixels:

    value = (y_axis_zero - y_bar_top) / (y_axis_zero - y_axis_top) * axis_max

The y-axis tick at 0 and the tick at 5000 kg/ha are taken from the axis tick
marks found in the same drawing. Uncertainty from reading geometry is
~0.2 pt (bar baseline is drawn at 212.935 vs axis 213.138) = ~7 kg/ha.

Bar-to-treatment mapping (left to right) is read from the rendered figure:
RCT-WCT, RNT-WCT, RCT-WNT, RNT-WNT; black = 2009, grey = 2010 (legend).

Output: extraction/figures/figure_digitised.csv (records in the same schema as
extraction/verified/verified_records.csv)
"""
import csv
import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_CSV, PAPERS_DIR  # noqa: E402

FIELDS = ["record_id", "paper", "site", "category", "treatment", "treatment_level", "crop", "year", "date",
          "depth_top_cm", "depth_bottom_cm", "variable", "value", "value_text", "se", "unit", "method",
          "page", "location", "source_type", "note"]


def pandey_fig8():
    doc = fitz.open(PAPERS_DIR / "Pandey_2012.pdf")
    page = doc[9]  # PDF page 10
    ticks, bars, caps = [], [], []
    for d in page.get_drawings():
        r = d["rect"]
        if not (60 <= r.y0 and r.y1 <= 216 and r.x1 <= 290):
            continue
        kinds = [it[0] for it in d["items"]]
        if kinds == ["l"] and abs(r.height) < 0.01 and 71 < r.x0 < 72.5:
            ticks.append(r.y0)                                  # y-axis tick marks
        elif kinds == ["re"] and 5 < r.width < 20 and r.height > 1 and d.get("fill"):
            bars.append((r.x0, r.y0, r.x1, d["fill"][0]))       # filled bars
        elif kinds == ["l"] and abs(r.width) < 0.01 and r.height > 0.5 and 80 < r.x0 < 288 and r.y1 < 213:
            caps.append((r.x0, r.y0, r.y1))                     # error-bar vertical segments
    ticks = sorted(set(round(t, 3) for t in ticks))
    y_top, y_zero = ticks[0], ticks[-1]
    assert len(ticks) == 6, f"expected 6 y ticks (0..5000), got {ticks}"
    scale = 5000.0 / (y_zero - y_top)
    bars = sorted(set(bars))
    assert len(bars) == 8, f"expected 8 bars, got {len(bars)}"
    order = ["RCT-WCT", "RNT-WCT", "RCT-WNT", "RNT-WNT"]
    recs = []
    for i, (x0, y0, x1, grey) in enumerate(bars):
        trt = order[i // 2]
        year = 2009 if grey < 0.5 else 2010
        value = (y_zero - y0) * scale
        xc = (x0 + x1) / 2
        se_seg = [c for c in caps if abs(c[0] - xc) < 1.0]
        se = (se_seg[0][2] - se_seg[0][1]) * scale if se_seg else None
        recs.append(dict(
            paper="Pandey_2012", site="BHU_Varanasi", category="crop", treatment=trt, treatment_level="full",
            crop="rice", year=year, variable="grain_yield", value=round(value, 0),
            se=round(se, 0) if se else "", unit="kg/ha", page=10, location="p.142 Fig. 8",
            source_type="figure_vector",
            method="digitised from PDF vector geometry (pipeline/digitise_figures.py)",
            note=(f"Bar top y={y0:.3f} pt, axis 0 at {y_zero:.3f} pt, 5000 at {y_top:.3f} pt; reading "
                  f"uncertainty ~±7 kg/ha. Figure-only value (no table in paper). Paper calls it 'grain weight' "
                  f"in caption but axis is 'Grain yield (Kg ha-1)'."),
        ))
    return recs


def ghosh_fig2():
    """Ghosh et al. (2017) Fig. 2 (PDF page 8): active / passive C pools, 'Mg C ha-1'.

    Eight vector panels (a-h), every y-axis in steps of 2 Mg C/ha. Used only by
    QAQC check C10 to test whether Table 3/4 values (unit not printed) equal the
    pools plotted in Mg C/ha. Panel layout (read from the rendered figure):
      left column  a,c,e,g = crop rotation (RW/RWRC lowland; MW/MWMC upland)
      right column b,d,f,h = nutrient management (CT/RDF/ORG)
      rows: a,b lowland active; c,d lowland passive; e,f upland active; g,h upland passive
    Within each treatment: 3 bars = 0-0.2 m (dark), 0.2-0.4 m (light), 0.4-0.6 m (mid grey).
    """
    doc = fitz.open(PAPERS_DIR / "Ghosh_2017.pdf")
    page = doc[7]
    bars, ticks = [], []
    for d in page.get_drawings():
        r = d["rect"]
        kinds = [it[0] for it in d["items"]]
        if kinds == ["re"] and d.get("fill") and 8 < r.width < 40 and r.height > 0.5:
            bars.append((r.x0, r.y0, r.x1, r.y1))
        elif kinds == ["l"] and abs(r.height) < 0.01 and r.width < 4:
            ticks.append((r.x0, r.y0))
    bars = sorted(set((round(a, 2), round(b, 2), round(c, 2), round(e, 2)) for a, b, c, e in bars))
    panels = {}
    for b in bars:
        col = "L" if b[0] < 300 else "R"
        panels.setdefault((col, round(b[3])), []).append(b)
    layout = {  # (column, row index by baseline order) -> (site, pool, treatments)
        ("L", 0): ("IIPR_Kanpur_Lowland", "active", ["RW", "RWRC"]),
        ("R", 0): ("IIPR_Kanpur_Lowland", "active", ["CT", "RDF", "ORG"]),
        ("L", 1): ("IIPR_Kanpur_Lowland", "passive", ["RW", "RWRC"]),
        ("R", 1): ("IIPR_Kanpur_Lowland", "passive", ["CT", "RDF", "ORG"]),
        ("L", 2): ("IIPR_Kanpur_Upland", "active", ["MW", "MWMC"]),
        ("R", 2): ("IIPR_Kanpur_Upland", "active", ["CT", "RDF", "ORG"]),
        ("L", 3): ("IIPR_Kanpur_Upland", "passive", ["MW", "MWMC"]),
        ("R", 3): ("IIPR_Kanpur_Upland", "passive", ["CT", "RDF", "ORG"]),
    }
    recs = []
    for col in ("L", "R"):
        keys = sorted(k for k in panels if k[0] == col)
        for row, key in enumerate(keys):
            site, pool, trts = layout[(col, row)]
            pb = sorted(panels[key], key=lambda b: b[0])
            base = max(b[3] for b in pb)
            xmin = min(b[0] for b in pb)
            ptk = sorted({round(t[1], 2) for t in ticks if t[0] < xmin and xmin - t[0] < 30
                          and base - 130 < t[1] < base + 2})
            step = (ptk[-1] - ptk[0]) / (len(ptk) - 1)          # pt per 2 Mg C/ha
            for i, b in enumerate(pb):
                trt = trts[i // 3]
                depth = [(0, 20), (20, 40), (40, 60)][i % 3]
                val = (base - b[1]) / step * 2.0
                recs.append(dict(
                    paper="Ghosh_2017", site=site, category="qaqc_reference", treatment=trt + " [marginal mean]",
                    treatment_level="marginal_mean", year=2011, depth_top_cm=depth[0], depth_bottom_cm=depth[1],
                    variable=f"{pool}_C_pool_fig2", value=round(val, 2), unit="Mg C/ha", page=8,
                    location="p.436 Fig. 2", source_type="figure_vector",
                    method="digitised from PDF vector geometry (pipeline/digitise_figures.py)",
                    note=f"Panel axis step {step:.2f} pt per 2 Mg C/ha; reading uncertainty ~±0.05 Mg C/ha. "
                         f"Used only for QAQC C10 (unit inference for Tables 3-4)."))
    return recs


def main():
    recs = pandey_fig8() + ghosh_fig2()
    for i, r in enumerate(recs, 1):
        r["record_id"] = f"FIG-{i:04d}"
    FIGURES_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(FIGURES_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in recs:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    for r in recs:
        if r["paper"] == "Pandey_2012":
            print(f"[digitise] Pandey Fig.8 {r['treatment']} {r['year']}: {r['value']} ± {r['se']} kg/ha")
    print(f"[digitise] Ghosh Fig.2: {sum(r['paper'] == 'Ghosh_2017' for r in recs)} pool values")
    print(f"-> {FIGURES_CSV}")


if __name__ == "__main__":
    main()
