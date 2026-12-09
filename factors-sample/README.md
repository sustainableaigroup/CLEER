# CLEER Factors: Sample Package

CLEER Factors are the data behind the [CLEER Dashboard](https://cleerdash.sustainableaigroup.com/): per-token energy factors for closed and
open AI models, and the provider factors that turn energy into greenhouse gas emissions and water. They let
you calculate the footprint of your own AI usage from the token counts in your usage data or billing export,
for GHG inventories and engineering telemetry.

This folder shows the structure of a licensed release, for release 1226, so you can judge the
integration work before you buy. **Every number in it is synthetic.** The model names (`example-large`,
`example-small`, `example-flash`, `example-open-120b`) and providers (`lab-a`, `lab-b`, `lab-c`) are made up,
and the version strings read `CLEER-Text-SAMPLE`, `CAIEC-SAMPLE` and `CAIWC-SAMPLE`. Do not use these values
in a calculation.

View it online: <https://cleerdash.sustainableaigroup.com/factors-sample/>

## In this folder

| File | What it is |
| --- | --- |
| [`README.md`](README.md) | This page, as Markdown |
| [`spec-preview.md`](spec-preview.md) | The CLEER Implementation Specification, with licensed values removed |
| [`schema.json`](schema.json) | Every column of both factor tables, with its type and meaning |
| [`cleer_model_factors.sample.csv`](cleer_model_factors.sample.csv) | Model factor table: synthetic rows in the release format |
| [`provider_factors.sample.csv`](provider_factors.sample.csv) | Provider factor table: synthetic rows in the release format |
| [`sample_usage.csv`](sample_usage.csv) | Usage input, one row per model and day, as the specification defines it |
| [`sample_results.csv`](sample_results.csv) | What the reference implementation calculates from that usage and the sample tables |
| [`cleer-factors-sample.zip`](cleer-factors-sample.zip) | Everything above in one file |

The sample tables have 4 models and 4 provider rows. A release covers every closed and
open model on the [CLEER Dashboard](https://cleerdash.sustainableaigroup.com/), and the provider rows for each closed-model provider, the
serving providers of open-weight models and a default.

## What a licensee receives each quarter

| File | Contents |
| --- | --- |
| `cleer_model_factors.csv` | Energy per input, cached and output token for every model covered, with standard deviations and a proxy-quality score |
| `provider_factors.csv` | Per provider: server and idle uplifts, PUE, grid carbon intensity, construction and hardware emissions, model-development ratio and water factors, each with its evidence tier |
| `spec.md` | The CLEER Implementation Specification: usage fields, model-name matching, the calculation, validation checks and assumptions |
| `cleer_reference.py` | A reference implementation in Python (standard library only), with sample usage |
| `reference_case.json` | A test case with expected values, to check your own implementation end to end |
| `manifest.json` | Versions, quality-check result and checksums of every file |

Releases come out quarterly and are named by month and year (0926, 1226, 0327). Each release is complete:
it replaces the previous one, and released files are never changed afterwards.

## Methods

- Per-token energy: [CLEER Technical Report](https://reports.sustainableaigroup.com/CLEER-Tech-Report)
- Emissions accounting: [Closed AI Emissions Calculation (CAIEC)](https://reports.sustainableaigroup.com/ai-emissions/)

## Licensing

To license CLEER Factors, [contact Sustainable AI Group](https://sustainableaigroup.com/#contact).
