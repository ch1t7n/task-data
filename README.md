# DayCent input extraction & QAQC pipeline (Pandey 2012, Ghosh 2017, Sarkar 2011)

An AI-assisted extraction pipeline and a QAQC pipeline that turn three field-experiment papers
into DayCent-ready Excel workbooks, with a full QAQC log and a measured extraction accuracy.
The method is explained in [report/Technical_Report.docx](report/Technical_Report.docx).

## Deliverables

| Deliverable | File |
|---|---|
| DayCent-ready dataset, all papers | [outputs/DayCent_inputs_ALL.xlsx](outputs/DayCent_inputs_ALL.xlsx) |
| One workbook per paper | `outputs/<paper>_DayCent_inputs.xlsx` |
| QAQC log (every check, result, action) + review queue + hand-check | [qaqc/QAQC_log.xlsx](qaqc/QAQC_log.xlsx) |
| Extraction accuracy | [qaqc/accuracy_report.json](qaqc/accuracy_report.json), `qaqc/manual_check_results.csv`, `qaqc/manual_check_sample.csv` |
| Technical report (about 3 pages) | [report/Technical_Report.docx](report/Technical_Report.docx) |
| Prompts used for the AI step | [prompts/](prompts/) |
| Pipeline code | [pipeline/](pipeline/) |

## Workbook layout (each `.xlsx`)

- **Evidence sheets** (one row per reported value, tidy format as in the assignment's SOC example):
  `Site`, `Treatments`, `Soil_Initial`, `Crop_Rotation`, `Tillage`, `Fertiliser_Organic`, `Irrigation`, `Soil_End`.
  Columns: `paper, site, treatment, treatment_level, crop, year, date, depth_top_cm, depth_bottom_cm, variable,
  value, value_text, se, unit (as printed), value_std, unit_std, method, page, location, source_type, qaqc_flags,
  review_required, daycent_usable, note`.
- **DayCent drafts**: `DayCent_site100`, `DayCent_soils_in` (13 soils.in columns), `DayCent_schedule` (CROP/PLTM/HARV/CULT/FERT/OMAD/IRRI events), `DayCent_mapping`.
- **Supporting sheets**: `Derived_Values` (SOC stocks, elemental P/K), `Figure_Reference`, `Missing_Data`, `Assumptions`, `QAQC_Log`, `Review_Queue`.
- Colours: orange row = human review required; red row = withheld from DayCent drafts; blue cell = estimate not taken from the paper.

## How to run

The three input papers go in `papers/` as `Pandey_2012.pdf`, `Ghosh_2017.pdf` and `Sarkar_2011.pdf`
(they are not in the public GitHub copy because of journal copyright; they were provided with the assignment).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python pipeline/run_all.py
```

```bash
ANTHROPIC_API_KEY=... .venv/bin/python pipeline/run_all.py --llm --images
```

The second command runs the deterministic steps (no API needed). The third also runs the Claude extraction
step and scores its output against the verified dataset (`qaqc/accuracy_report.json`, section C).

Pipeline steps (`pipeline/`):

1. `ingest.py` - PyMuPDF text per page, page images, table-finder attempt, OCR fallback, PDF SHA-256 -> `data/interim/`
2. `extract_llm.py` - Claude (`claude-opus-5-5`) with `prompts/*`, JSON-schema structured output -> `extraction/llm_raw/`
3. `extraction/verified/verified_records.py` - the verified dataset (every value with page/table source) -> `verified_records.csv`;
   `digitise_figures.py` - values from vector figures (Pandey Fig. 8 yields; Ghosh Fig. 2 pools for QAQC)
4. `qaqc.py` - 19 checks (C01-C19; C14 = independent ordered re-parse of all 559 table values, in `verify_tables.py`) -> `qaqc/qaqc_log.csv`, `dataset_qaqc.csv`, `derived_values.csv`, `completeness_matrix.csv`
5. `accuracy.py` - text-layer fidelity, seeded hand-check sample (+ Wilson CI), LLM-vs-verified comparison
6. `export_excel.py` - workbooks in `outputs/` and `qaqc/QAQC_log.xlsx`

## Important notes (read before using the data)

- **The LLM step was not run through the API here.** No Anthropic credential was available in the build environment.
  The extraction in `extraction/verified/` was produced by Claude Opus 5.5 working interactively under the same rules as
  `prompts/system_prompt.md`, then checked value by value against the rendered pages (110-200 dpi).
  `extraction/llm_raw/` is created when `extract_llm.py` is run with a key.
- The hand-check (60/60 match, Wilson 95% CI 94.0-100%) was done by the same AI, so it is **not independent**.
  An independent human should re-check `qaqc/manual_check_sample.csv` before the data are used for MRV.
- 243 records are in the human-review queue. Key items: Ghosh Tables 3-4 have **no unit** (most likely Mg C/ha per 20-cm layer;
  not converted); Pandey RNT-WNT bulk density 2.53 g/cm3 (implausible); Pandey coordinates are ~97 km from Varanasi;
  Sarkar end-of-experiment SOC has no stated depth; Sarkar total N unit is probably % rather than g/kg.
- Ghosh and Sarkar report soil and yield results only as factor-level (marginal) means, not full treatment combinations.
- Field capacity and wilting point in `DayCent_soils_in` are Saxton & Rawls (2006) pedotransfer **estimates**, not paper data.
- Daily weather (needed by DayCent) is not in the papers; source it externally (e.g. IMD gridded data or NASA POWER) for the verified coordinates.

## Repository map

```
papers/                     input PDFs
prompts/                    system prompt, extraction prompt, JSON schema
pipeline/                   pipeline code (run_all.py orchestrates)
extraction/verified/        verified records (.py source + .csv) and verification_changes.csv
qaqc/                       QAQC log (QAQC_log.xlsx), accuracy report, hand-check sample and results
outputs/                    DayCent-ready Excel workbooks
report/                     technical report
```

Running `pipeline/run_all.py` also writes intermediate files: `data/interim/` (page text, page images, manifests),
`extraction/figures/` (values read from vector figures) and CSV copies of the QAQC tables in `qaqc/`.
