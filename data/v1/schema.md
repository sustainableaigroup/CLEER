# CLEER Dashboard Data — Schema v1.3.0

Frozen contract for `/data/v1/models.json`. The dashboard and any external
consumer bind to this shape. Breaking changes require `/v2/`; additive fields
may be introduced within v1.

## Files

| File | Purpose |
| --- | --- |
| `models.json` | Full payload. What the dashboard fetches. |
| `meta.json` | Version, counts, checksum, licences. Cheap to poll. |
| `cleer-dashboard-data.csv` | Same figures as a flat table, one row per model × workload. |
| `release.json` | Release name and version strings, written by CLEER Manager and read by `build_data.py`. `meta.json` repeats the release name as `release`. |

Frozen release snapshots live at `/data/v1/releases/{release}/`, where the
release is the month and year of the quarterly update (`0926`, `1226`,
`0327`). The paths above always serve the current release.

## What is deliberately absent

**Per-token energy intensities are not published.** The payload carries only
resolved per-session figures. Any field resembling a per-token intensity is a
defect — the build script fails on it.

## Top level

| Field | Type | Notes |
| --- | --- | --- |
| `schemaVersion` | string | Semver. `1.3.0`. |
| `generatedAt` | string | `YYYY-MM-DD`. Date the payload was built (shown as "Dashboard updated"). |
| `dataUpdated` | string | `YYYY-MM-DD`. Date of the current data release (shown as "Data updated"). Set in CLEER Manager each quarter. |
| `methodology.engine` | string | Energy estimation version, e.g. `CLEER-Text-1226`. |
| `methodology.accounting` | string | Emissions methodology version, e.g. `CAIEC-1226`. |
| `methodology.water` | string | Water methodology version, e.g. `CAIWC-1226`. Present only once water is published. |
| `methodology.capability_and_cost_source` | string | `Artificial Analysis`. |
| `methodology.capability_and_cost_snapshot` | string | `YYYY-MM`. Moves faster than the energy factors; keep visible wherever cost is shown. |
| `uncertainty.range_label` | string | Short name for the range in `lo`/`hi`, e.g. `1 SD`. Added in 1.3.0. |
| `uncertainty.description` | string | One or two sentences explaining the range, for display. Added in 1.3.0. |
| `scenario` | object | The single documented energy and carbon scenario. |
| `batchSizes` | number[] | The five standard batch sizes, for `batch_curve_wh`, in order. Each open model's measured sizes are in `models[].batch_sizes`. |
| `workloads` | object | Keyed `{use_case}.{tier}`, lowercase. |
| `models` | array | One entry per model, sorted by name. |

## `workloads[key]`

| Field | Type | Notes |
| --- | --- | --- |
| `use_case` | string | `Chat` or `Agentic`. |
| `tier` | string | `Light`, `Typical`, `Heavy`. |
| `unit` | string | The unit of one session. |
| `description` | string | Tooltip copy. Descriptive, never numeric. |

Token counts behind each workload are **not** published.

## `models[]`

| Field | Type | Notes |
| --- | --- | --- |
| `name` | string | Display name. Unique. |
| `kind` | string | `Closed` or `Open`. |
| `provider` | string | |
| `serving` | string | `GPU` or `TPU`. |
| `estimation_basis` | string | `CLEER proxy estimation`, `CLEER TPU calibration`, or `Directly measured`. |
| `confidence` | number \| null | 0–1. Null for TPU and open models. |
| `hardware` | string | |
| `intelligence_index` | number \| null | Artificial Analysis Intelligence Index. |
| `release_month` | string \| null | `YYYY-MM`. |
| `selected_batch_size` | number \| null | Open models only. A point in `batch_sizes`. |
| `batch_sizes` | number[] \| null | Open models only. The batch sizes measured for this model, increasing; they can differ between models. Added in 1.2.0. |
| `proxies` | array | `{name, weight}`. Five entries for proxy-estimated models, empty otherwise. |
| `verbosity_factor` | number \| null | Model's output tokens per task on the Artificial Analysis Intelligence Index, divided by the median across models with data. Null when no verbosity data exists (all open models, older closed models). |
| `development` | object \| null | `ratio`: development accelerator energy per unit of serving accelerator energy (CAIEC §9.3); `idle_uplift`: idle uplift on development energy (1.0: none). The dashboard adds development when its toggle is on (CAIEC §9.5). Open models carry the sector ratio, for comparison. Null in older data. Added in 1.2.0. |
| `results` | object | Keyed by workload. Same token workload for every model. |
| `results_verbosity_adjusted` | object \| null | Same shape as `results`, with each model's output tokens scaled by `verbosity_factor`. Input tokens unchanged. Null when `verbosity_factor` is null. Added in 1.1.0. |

### `results[workloadKey]`

| Field | Type | Notes |
| --- | --- | --- |
| `energy_wh.mean` | number | Total facility energy for one session. |
| `energy_wh.sd` | number \| null | Null for open models. |
| `energy_wh.lo`, `energy_wh.hi` | number \| null | Low and high ends of the range named in `uncertainty.range_label`. Use these to draw ranges rather than `mean ± sd`: from 1226 the range is not symmetric around the estimate. Null for open models. Added in 1.3.0. |
| `carbon_gco2e.mean` | number | |
| `carbon_gco2e.sd` | number \| null | Null for open models. |
| `carbon_gco2e.lo`, `carbon_gco2e.hi` | number \| null | As for energy. Added in 1.3.0. |
| `cost_usd` | number \| null | Same token basis as energy. |
| `energy_components_wh` | object | `accelerator`, `host`, `idle`, `cooling`. Sums to `energy_wh.mean`. |
| `carbon_components_gco2e` | object | `operational`, `embodied`, `construction`. Sums to `carbon_gco2e.mean`. |
| `batch_curve_wh` | (number \| null)[] | Open models only. Aligned to `batchSizes`; null where the model was not measured at that size. |
| `batch_curve_measured_wh` | number[] | Open models only. Energy for one session at each of the model's `batch_sizes`, aligned to it. Use this for the full measured curve. Added in 1.2.0. |

## Consumer notes

- **Nulls are meaningful.** A null SD or range means the quantity does not apply, not zero. Render nothing rather than a zero band.
- **Components sum to totals** within floating-point tolerance (~1e-9 relative). Do not re-derive totals by summing.
- **Confidence bands**: >0.85 strong, 0.55–0.85 good, 0.30–0.55 weaker, <0.30 extrapolated.
- **One workload for every model by default.** In `results`, differences reflect the model, not usage, and verbosity is held constant. `results_verbosity_adjusted` relaxes that for output tokens only.
- **Figures are estimates** under one documented scenario, each with a range (`lo`–`hi`).
