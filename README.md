# CLEER Dashboard

Public data and code for the [CLEER Dashboard](https://cleerdash.sustainableaigroup.com/) by
[Sustainable AI Group](https://sustainableaigroup.com/), which estimates the energy and carbon of
AI inference for closed and open models. Methodology: [CLEER Technical Report](https://reports.sustainableaigroup.com/CLEER-Tech-Report).

## Changelog
Data releases follow the CLEER version (e.g. CLEER-Text-0926) with quarterly updates; dashboard
features may be updated between data releases.

### Unreleased · Dashboard update
- **Ranges.** The model list shows the estimate only; the shaded band still shows the range. An
  expanded model shows the estimate and the range's ends above the proxy chart. Compare says
  **Ranges overlap** when two models can't be told apart. "Central estimate" is now "estimate".
- **Simpler rows.** The confidence dots and the Open/TPU badges are gone; confidence and model
  type are in the expanded card. Open models' bars are marked "measured". The number sits further
  left and the bar is wider.
- **More models above the fold.** The header is one line of report links (Energy, Carbon, and
  Water once published). Data versions and date, "Dashboard updated", Acknowledgements and
  GitHub move to the footer. The two toggles sit beside
  the session slider with shorter labels (**Adjust for verbosity**, **Include development**) and
  the session description moves to an info bubble. Providers and sort are dropdowns, and rows
  are slightly shorter.
- Data schema 1.3.0: adds `lo`/`hi` to `energy_wh` and `carbon_gco2e`, and a top-level
  `uncertainty` block (range label and description). `sd` is unchanged. The dashboard falls back
  to `mean ± sd` for data built before 1.3.0.
- Added a **CLEER Factors sample package** at `/factors-sample/`: the licensed files' structure with
  synthetic values (spec preview, table schema, sample tables, sample usage and results). Linked from
  the CLEER Factors banner. Written by CLEER Manager with each release.
- **Energy by batch size** now shows the batch sizes each open model was measured at. From the
  1226 data some models add a batch-16 point, so sizes can differ between models.
- Hardware line shows input separately when it ran on a different GPU count or batch size.
- Added **Account for model development?** toggle. When on, each session includes its share of
  the provider's training, research and experimentation, using the development ratio from the
  Closed AI Emissions Calculation (§9; see Beyond Inference). Open models get the same ratio,
  for comparison. Model cards list the multiplier for each phase.
- **CLEER Feed** is now **CLEER Factors**; mentions of API access removed.
- Data schema 1.2.0: adds `models[].batch_sizes`, `models[].development` and
  `results.batch_curve_measured_wh`.
  Existing fields are unchanged; `batch_curve_wh` stays aligned to `batchSizes`, with null
  where a size was not measured.

### 2026-10-30 · Dashboard update
- Added **Account for verbosity variation?** toggle. When on, each model's output tokens are
  scaled by its verbosity relative to the median model, based on Artificial Analysis
  Intelligence Index output tokens per task. Models without verbosity data are hidden while
  the toggle is on.
- Header now shows **Data updated** (current data release) and **Dashboard updated**
  (latest build) separately.
- Data schema 1.1.0: adds `verbosity_factor`, `results_verbosity_adjusted` and `dataUpdated`.
  Existing fields are unchanged.

### 2026-09-29 · Launch (CLEER-Text-0926)
- Public launch of the CLEER Dashboard: 51 models (35 closed, 16 open) across chat and agentic
  workloads, with energy and carbon per session and adjustable PUE and grid intensity.

## License

This repository uses separate licenses for software and data:

- Software in `/app` and `/scripts` is licensed under the
  [Apache License 2.0](LICENSE).
- Data in `/data` is licensed under the
  [Creative Commons Attribution-NonCommercial 4.0 International License](data/LICENSE).

Commercial use of the data requires separate written permission from
[Sustainable AI Group](https://sustainableaigroup.com/).

Unless explicitly stated otherwise, documentation and other repository content
are licensed under the Apache License 2.0.
