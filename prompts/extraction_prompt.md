## Task

Extract every DayCent-relevant input reported in the paper below, for every
treatment, into a flat list of records (long / tidy format).

Paper ID: {paper_id}

## What to extract (categories and variables)

| category | variables (use these names) |
|---|---|
| site | site_name, latitude, longitude, elevation, climate_zone, annual_rainfall, mean_annual_Tmax, mean_annual_Tmin, soil_classification, experiment_period, experimental_design |
| treatment | treatment_definition (one record per treatment code, with its description in value_text) |
| soil_initial | layer depths, sand, silt, clay, texture_class, bulk_density, pH, SOC, total_N, field_capacity, wilting_point, Ksat (saturated hydraulic conductivity), CEC — for the pre-treatment / baseline soil |
| crop | rotation, cultivar, sowing_date, transplanting_date, harvest_date (or season windows if exact dates are absent), grain_yield, straw_yield |
| tillage | tillage_event (implement + timing in value_text), tillage_depth |
| fertiliser | N_rate_total, P_rate_total, K_rate_total, N_application (one per split, with timing), product types, other nutrients |
| organic | FYM / manure / compost rate and its nutrient or C content |
| residue | residue_management (retained / removed / incorporated), residue_rate |
| irrigation | irrigation_regime, irrigation_amount_per_event, number_of_irrigations, irrigation dates, method |
| soil_end | end-of-experiment SOC (and fractions), bulk_density, depth, method of SOC determination, unit, sampling date |

## Record fields

- `category`, `variable` — from the table above.
- `treatment` — treatment code exactly as used in the paper ("ALL" for site-wide).
- `treatment_level` — "full", "marginal_mean", "factor_level", "baseline" or "site".
- `crop`, `year`, `date` (ISO yyyy-mm-dd if a full date is printed).
- `depth_top_cm`, `depth_bottom_cm` — in cm; convert m to cm only for depth and say so in `note`.
- `value` — number as printed (string), empty for text-only facts.
- `value_text` — text facts (implement names, product names, descriptions).
- `se` — the ± value if printed.
- `unit` — as printed, or "not stated".
- `method` — analytical / sampling method if stated.
- `page`, `location` (e.g. "Table 3", "Sect 2.2"), `source_type` ("table" | "text" | "figure" | "caption").
- `quote` — the shortest verbatim snippet that contains the value (max 25 words).
- `needs_review` (bool) and `note`.

## Specific checks to perform while extracting

- Cross-read abstract, methods, results tables and figure captions; if the same
  quantity appears with different numbers, emit both and flag both.
- Check that the treatments used in the tables match the treatments declared in
  the methods; note any table treatment code that is not defined.
- If a table has no unit row, say so; do not borrow a unit from another table
  without flagging it.

## Paper text (PyMuPDF text layer, page-delimited)

{paper_text}
