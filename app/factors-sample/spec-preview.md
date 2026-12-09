# CLEER Implementation Specification

Sustainable AI Group (SAIG)

**Preview for release 1226.** This copy of the CLEER Implementation Specification has every licensed value removed. Example values come from the synthetic rows in this folder. Licensees receive the full specification with each quarterly release.

Sections marked as generated are filled in from the release's tables each time a release is built, and checked against them, so they always match the files delivered with this specification.

## 1. Roles and responsibilities

We provide 2 reference tables as CSVs and the calculation logic below. You implement the joins and calculations in your own system and are responsible for the output. Every usage source that reports tokens runs on the token path described here; sources that report only requests or users are covered in §6.

| Component | Owner | Refresh |
| --- | --- | --- |
| Usage data | You | Per your existing data arrangements |
| CLEER model factor table | SAIG | Quarterly releases (0926, 1226, 0327, ...), under your licence |
| Provider factor table | SAIG | Reviewed each quarterly release; new version when a factor or its evidence changes |
| Join, calculation, rollup | You | Every run |

Everything SAIG provides is a flat CSV with a version string. Each calculated result can be reproduced from the usage row, `cleer_version` and `CAIEC_version`. No other part of our systems affects the output. This allows a future move to an API without changing your calculation logic.

We also provide a reference implementation in Python (`cleer_reference.py`). It runs the crosswalk, calculation and validation in this specification against the 2 CSVs and writes every intermediate value as an output column. Use it to check your implementation and as a starting point for your own; it is not production code and is provided as is. Where the script and this specification differ, the specification applies.

The calculation implements the Closed AI Emissions Calculation ([CAIEC](https://reports.sustainableaigroup.com/ai-emissions)); section references to CAIEC point to it.

Your rights to use the factors come from your licence agreement. They cover the uses set out there and do not include distributing the factor tables themselves. We recommend including a customer identifier on every usage and output row so each customer's results can be reproduced and restated separately.

The calculation produces 2 figures. The inference footprint covers the energy used to answer your requests. The inventory footprint adds your allocated share of the energy the provider spent developing the models you used. Both use the same usage rows and reference tables and appear in separate columns on every output row. §5 sets out the arithmetic; the Two footprints subsection explains which figure to use in each report.

From the release in which the provider table includes water factors, the same rows also give water in litres (§5, Step 7): water used on site, mostly for cooling, water consumed at power plants to generate the electricity, and water used to manufacture the hardware. Each volume has a scarcity-weighted result beside it, for both footprints. Water follows the Closed AI Water Calculation (CAIWC).

## 2. Usage data fields and their use

Token-type usage rows:

| Field | Use |
| --- | --- |
| `activity_date` | Pass through. Daily grain is recommended: it lets you aggregate to any reporting period without a separate period field |
| `tool` | Pass through, for your own reporting cuts. For open-weight models it also identifies the serving provider (below) |
| `provider` | Join key to the provider factor table. For closed models, use the provider listed in the CLEER table (anthropic, google, openai), not the cloud platform the request was billed through: Claude on Bedrock is anthropic, and OpenAI models on Azure OpenAI are openai. For open-weight models (`open_weight` = TRUE), use the company that served the request, from the table below. The serving provider's development factor applies (CAIEC §9.5) |
| `data_center_region` | Optional. The region where inference ran, only where the platform confirms it (§2.1). Selects regional factors (§8). Write it as the platform's own region code with the platform as a prefix: `aws:us-east-1`, `azure:swedencentral`, `gcp:us-central1`. The region on a bill is often where the request was sent, not where it ran: leave this null unless §2.1 says the two are the same. Capture it now even without regional factors: periods with regions recorded can be recalculated when SAIG's regional factors are released (§8) |
| `inference_scope` | Optional. How far the request could be routed: `region`, a geography (`geo:us`, `geo:eu`, `geo:apac`, `geo:jp`, `geo:au`) or `global` (§2.1). Not used in the calculation today; record it so a later release can apply geography-level factors |
| `model_name` | Join key to the CLEER table (`cleer_model_id`), through the crosswalk in §3 |
| `product` | Pass through. Informs the cached-input treatment (§5) but does not change the arithmetic today |
| `uncached_input_tokens` | Calculation input, counted at full input intensity. Excludes cache reads and cache writes |
| `cached_input_tokens` | Calculation input, counted at the cache-read intensity, see §5 |
| `cache_creation_input_tokens` | Calculation input, counted at *full* input intensity, see §5 |
| `output_tokens` | Calculation input, counted at output intensity. Includes reasoning or thinking tokens |
| `input_tokens`, `total_tokens` | Validation only (§7) |
| `requests` | Validation only. Not an input to the energy calculation |
| `cost_usd` | Not used. Token counts fully specify the activity |
| API key, project, team, user or customer identifiers | Not used. Attribution metadata; retain for your own allocation. Carry the customer identifier through to every output row (§1) |
| Out-of-scope usage | Image (GPT Image, ChatGPT Image), audio and transcription, realtime and embedding models, and non-inference charges such as storage and data transfer are outside the current scope. Exclude them and report their volume separately |

Serving provider for open-weight models, matched on the `tool` field:

<!-- cleer:check serving-providers -->
| `tool` contains | Serving provider |
| --- | --- |
| bedrock | amazon |
| azure | microsoft |
| cursor | cursor |

A `tool` that matches none of these joins the default provider row and is flagged.

**Mapping provider telemetry:** Providers report cached and reasoning tokens differently, so check each source against the field definitions above before the first run. Anthropic reports input tokens excluding cache reads and cache writes, which it gives as separate counts. OpenAI and Google report input tokens including cached tokens, so `uncached_input_tokens` is the reported input minus the cached count. OpenAI includes reasoning tokens in its output token count. Google reports thinking tokens separately: `output_tokens` is `candidatesTokenCount` plus `thoughtsTokenCount`, and `toolUsePromptTokenCount` (tool results fed back to the model) is added to `uncached_input_tokens`. Google's `totalTokenCount` is the sum of the prompt, candidate, tool-use prompt and thinking counts, so the mapped fields reconcile to it (§7). Do not derive output as total minus prompt: that would count tool-use prompt tokens as output. The convention follows the model provider, not the platform: Claude usage on Bedrock follows the Anthropic convention, and Azure OpenAI follows the OpenAI convention. Check exports from other tools, such as Cursor, against the field definitions above before the first run.

Where a source does not distinguish cache writes from uncached input, no adjustment is needed (CAIEC §4.2). Where it reports no cache breakdown at all, count all input as uncached and leave `cached_input_tokens` at zero. Do not borrow a cache rate from another workload or tool (CAIEC §3.3).

**Minimum fields:** Token-type rows need `activity_date`, `provider`, `model_name` and the token counts, and `tool` for open-weight models; the other fields are optional or pass through. No other fields need to be added.

### 2.1 Serving region

Billing exports and usage APIs show a region for most cloud usage, but that is usually the region the request was sent to or billed in, not where the model ran. Cross-region inference, global and data-zone deployments, and global endpoints route each request to whichever data center has capacity, within a geography or anywhere. Set `data_center_region` only where the platform confirms that inference ran in that region; otherwise leave it null and record `inference_scope`.

| Platform and routing | How it shows in usage data | Where inference runs | `data_center_region` | `inference_scope` |
| --- | --- | --- | --- | --- |
| Amazon Bedrock, in-region (direct model ID, no prefix) | Region in the usage type or line item: `…Nova Lite-input-tokens in us-east-1 (N. Virginia)` | The region called | `aws:us-east-1` | `region` |
| Amazon Bedrock, geographic inference profile (`us.`, `eu.`, `jp.`, `au.`, `apac.`) | Source region in the ARN or line item: `arn:aws:bedrock:eu-central-1:…:inference-profile/eu.anthropic.claude-sonnet-5`; `…\|eu-central-1\|Million Input Tokens Regional CRIS` | Any region in the profile's geography | Null, unless you have the processing region per request (below) | `geo:eu` |
| Amazon Bedrock, global inference profile (`global.`) | Source region, as above | Any supported commercial region worldwide | Null, unless you have the processing region per request | `global` |
| Azure OpenAI or Foundry, Standard or Regional Provisioned | Resource location at the end of the meter: `…text-embedding-3-large-regional Tokens - SE Central` | The deployment region | `azure:swedencentral` | `region` |
| Azure, Data Zone deployment | `DZ`, `Dz`, `DZone` or `Data Zone` in the meter: `…gpt 4.1 cached Inp Data Zone Tokens - SE Central` | Anywhere in the data zone (US, EU or APAC) | Null | `geo:eu` |
| Azure, Global deployment | `Gl`, `Glbl` or `glbl` in the meter: `…gpt 4.1 Inp glbl Tokens - US East` | Any Azure region where the model is deployed | Null | `global` |
| Google Vertex AI, regional endpoint | Location in the endpoint: `us-central1` | Within the country or multi-region of that location, not necessarily that region | Null | `geo:us` (European locations: `geo:eu`) |
| Google Vertex AI, multi-region or global endpoint | Location `us`, `eu` or `global` | The multi-region, or anywhere | Null | `geo:us`, `geo:eu` or `global` |
| Claude API | `inference_geo` on the request and in the response's usage | `"us"`: US only; `"global"` (default): any geography | Null | `geo:us` or `global` |
| OpenAI API | Regional domain (`eu.api.openai.com`) and the project's residency region | Within that region where it supports regional processing; otherwise anywhere | Null | `geo:eu` and so on, or `global` |
| Tools and exports with no location (Cursor, OpenAI usage export) | None | Unknown | Null | Null |

Read the routing from the model ID or deployment type, not from the price tier. In Bedrock line items, "Regional" marks the geographic price tier as opposed to the global one; it does not mean the request stayed in the region named on the line. Azure meter suffixes are display names: convert them to region codes (`SE Central` = `swedencentral`, `US East 2` = `eastus2`, `DE West Central` = `germanywestcentral`, `EU West` = `westeurope`).

The processing region can sometimes be recovered per request. For Bedrock cross-region inference, AWS CloudTrail records it in `additionalEventData.inferenceRegion` in the source region's log. Where you aggregate usage from those logs, set `data_center_region` from that field and `inference_scope` to `region`.

## 3. Model ID crosswalk

The first step is to map your raw `model_name` to a CLEER model ID, the join key for the factor table.

### 3.1 CLEER naming convention

CLEER model IDs are lowercase, hyphen-separated, in the order *family – version – weight class*:

```
claude-4.6-sonnet   claude-5-fable   claude-4.1-opus
gpt-4o              gpt-5.3          gpt-5.4-mini
gemini-2.5-pro      gemini-3-flash   gemini-3.1-flash-lite
```

CLEER distinguishes models by version and weight class, so model IDs omit date stamps and reasoning-level suffixes. A reasoning level controls how many tokens a model generates. It affects reported emissions through the output token count; the energy intensity per token stays the same.

OpenAI and Google already use family-version-class names (gpt-4o-mini, gpt-5-nano, gemini-2.5-flash-lite), so their IDs need only suffix stripping. Anthropic uses family-class-version (claude-sonnet-4-6), so Claude IDs also need reordering. These 2 rules cover every closed model in the current CLEER table. Open-weight models keep their published names (gpt-oss-120b, qwen3-30b-a3b, kimi-k2.6).

### 3.2 Matching

Apply the steps in this order: platform wrapper, Codex variants, Stage A, lookup against `cleer_model_id` and `alias`, then Stage B for any name not yet matched.

**Platform wrappers:** Models reached through a cloud platform carry its naming, for example `anthropic.claude-sonnet-4-5-20250929-v1:0` on Amazon Bedrock or `claude-sonnet-4-5@20250929` on Google Vertex AI. Remove the provider prefix and the platform version suffix before Stage A:

<!-- cleer:check wrapper-re -->
```
(?i)^(?:[a-z]+\.)?(?:anthropic|openai|google)[./]|(?:-v\d+(?::\d+)?|-\d+:\d+|@[\w-]+)$
```

The same pattern removes Bedrock cross-region inference prefixes (us., eu., apac., global.). Azure OpenAI usage can carry a deployment name you chose in place of the model name. Map each deployment to its `model_name` once, using your Azure configuration.

**Codex variants:** remove the `-codex` token before Stage A. A Codex model is a fine-tune of the base model with the same version and weight class, so it takes that model's factor:

<!-- cleer:check codex-re -->
```
(?i)-codex(?=-|$)
```

gpt-5.1-codex-mini resolves to gpt-5.1-mini, which falls back under §3.3 until it has a factor.

**Stage A: strip suffixes.** Removes date stamps, version numbers and reasoning-level tokens. The regex below handles the common naming patterns; review any unmatched names after the first run:

<!-- cleer:check stage-a-re -->
```
(?i)-(preview|exp|xhigh|high|thinking|max|low|minimal|spark|chat|latest|medium|\d{4}-\d{2}-\d{2}|\d{3,}(?![a-z])).*
```

Retain weight-class words such as mini, nano and lite in the CLEER ID. Stage A leaves them intact.

**Stage B: reorder and format.** If the string contains a weight-class word not in the final position, move it to the end; join adjacent numeric version fragments with a period.

<!-- cleer:check weight-classes -->
| Provider | Weight-class vocabulary |
| --- | --- |
| anthropic | haiku, sonnet, opus, fable, mythos |
| openai | mini, nano, luna, sol, terra |
| google | flash-lite, flash, pro |

**Aliases:** some models carry a name that does not identify the model behind them, such as Cursor's Composer models. The `alias` field of the CLEER table (§4.1) maps these to a `cleer_model_id`. Look up the Stage A output among the `cleer_model_id`s and aliases. On a match, use it and skip Stage B.

| Raw model_name | Source | Stage A | Stage B → CLEER ID |
| --- | --- | --- | --- |
| us.anthropic.claude-sonnet-4-5-20250929-v1:0 | Bedrock | claude-sonnet-4-5 | claude-4.5-sonnet |
| eu.anthropic.claude-sonnet-4-20250514-v1:0 | Bedrock | claude-sonnet-4 | claude-4-sonnet |
| us.anthropic.claude-haiku-4-5-20251001-v1:0 | Bedrock | claude-haiku-4-5 | claude-4.5-haiku |
| anthropic.claude-3-7-sonnet-20250219-v1:0 | Bedrock | claude-3-7-sonnet | claude-3.7-sonnet (unmatched, §3.3) |
| gpt-4o-2024-08-06 | Azure OpenAI | gpt-4o | gpt-4o |
| gpt-4.1-mini-2025-04-14 | Azure OpenAI, OpenAI API | gpt-4.1-mini | gpt-4.1-mini |
| gpt-5-chat-latest | OpenAI API | gpt-5 | gpt-5 |
| gpt-5.1-codex-max | OpenAI API | gpt-5.1 | gpt-5.1 |
| gpt-5.2-high | Cursor | gpt-5.2 | gpt-5.2 |
| claude-4.5-opus-high-thinking | Cursor | claude-4.5-opus | claude-4.5-opus |
| gemini-3.1-pro-preview | Cursor | gemini-3.1-pro | gemini-3.1-pro |
| o4-mini-2025-04-16 | OpenAI API | o4-mini | o4-mini (unmatched, §3.3) |
| openai.gpt-oss-120b-1:0 | Bedrock | gpt-oss-120b | gpt-oss-120b |
| composer-2.5 | Cursor | composer-2.5 | kimi-k2.6 (alias) |

### 3.3 Unmatched models

Some models in your data may have no matching `cleer_model_id`. CAIEC targets named-model coverage of at least 99.9% of token volume in each reporting period, allowing a small residual. Coverage changes between releases and requires public benchmark data or a provider energy disclosure for the model. Submit a Coverage Request for a missing model; SAIG aims to include it in the first quarterly release issued at least 30 days after the request. Until it is covered, apply the Fallback Procedure (CAIEC §3.4):

1. If the provider and tier are identifiable, assign the highest-intensity CLEER-covered model from the same provider and tier. For example, if Claude Opus 6 is not covered, use the highest-intensity Claude Opus factor available.
2. If the provider or tier cannot be identified, assign the highest-intensity model in the current CLEER table.

Highest intensity means the highest `energy_per_output_token_wh_mean`.

We recommend tracking the % of token volume covered by named CLEER factors versus the fallback in each period, and disclosing it. Coverage below 99.9% is the signal to request coverage for the largest unmatched models.

## 4. Reference tables

### 4.1 CLEER model factor table

One row per model, versioned with each CLEER release.

| Field | Example (synthetic) | Meaning |
| --- | --- | --- |
| `cleer_version` | CLEER-Text-SAMPLE | Version of methodology, with modality (text) and date of release (September 2026) |
| `cleer_model_id` | example-large | Join key to `model_name` |
| `provider` | lab-a | Organization that built the model. The join key to the provider table for closed models only (§2) |
| `hardware_class` | gpu-served | Cross-check against the provider table |
| `energy_per_input_token_wh_mean` | 2.47E-06 | Wh per uncached input token |
| `energy_per_input_token_wh_sd` | 5.13E-07 | Standard deviation. Blank on open-weight rows |
| `energy_per_output_token_wh_mean` | 7.39E-05 | Wh per output token |
| `energy_per_output_token_wh_sd` | 1.63E-05 | Standard deviation. Blank on open-weight rows |
| `cache_price_ratio` | 0.10 | Cache-read intensity as a fraction of input intensity. Per model, not a constant |
| `proxy_confidence` | 0.700 | Quality of the architectural match underlying the estimate. Blank where no proxy is used |
| `alias` | composer-2.5 | Other model names that take this row's factors, lowercase, separated by \|. Empty for most models |
| `open_weight` | FALSE | Model weights are public. Join on the serving provider, not the builder (§2) |

Derive the cache-read mean and standard deviation from the input figures as r × mean and r × sd. Separate cache-read columns would duplicate these values and could drift from them. Calculate both during the join.

Carry `proxy_confidence` into your output to identify models supported by stronger architectural matches. It is a relative quality signal, not a probability or an additional uncertainty term; uncertainty is already captured by the standard deviations. Two groups of models omit this field because their estimates do not rely on an open-model proxy. Gemini estimates use Google's published accelerator-energy disclosure (CLEER Technical Report, Annex A). Open-weight estimates are measured on the model itself.

Open-weight rows also carry no standard deviations. CLEER's standard deviations describe the uncertainty in projecting open-model measurements onto closed models, and a directly measured model involves no projection. The factor is still not exact: your serving provider's hardware and batching may differ from our benchmark conditions. That difference is not quantified, so rollups that include open-weight usage carry a slightly narrower band than the full uncertainty.

An alias assigns activity to the model behind it (CAIEC §3.3). Aliases can change between releases, for example when a model gets its own factor, and a change to them changes `cleer_version`.

Each release lists here every model it covers, by provider. The current list of models is on the [CLEER Dashboard](https://cleerdash.sustainableaigroup.com/).

### 4.2 Provider factor table

The provider factor table has 1 row per provider. The factors describe the provider's infrastructure and join on `provider`.

| Field | Meaning |
| --- | --- |
| `CAIEC_version` | Version of the Closed AI Emissions Calculation |
| `provider` | Join key |
| `hardware_class` | Cross-check against the CLEER table's value |
| `host_uplift` | Server beyond the accelerator: CPU, memory, networking, power supply losses |
| `idle_uplift` | Machines provisioned but not actively serving |
| `pue` | Cooling and power distribution |
| `pue_rung` | Which evidence tier the PUE came from (1 best, 3 default) |
| `grid_ci_gco2e_per_kwh` | Electricity carbon intensity |
| `grid_ci_rung` | Evidence tier, 1 best, 4 = documented behind-the-meter gas generation |
| `construction_gco2e_per_kwh` | Data-center building and plant, amortized |
| `embodied_gco2e_per_kwh_accel` | Hardware manufacturing, amortized |

The development fields (`dev_ratio`, `dev_ratio_rel_sd`, `dev_ratio_rung`, `dev_idle_uplift`) are described in §4.3. The water fields (`CAIWC_version` and the factors after it) are described in §4.4; a release without water factors has no such columns.

Every emissions factor in the supplied table is in gCO₂e/kWh. CAIEC's prose gives grid intensity in kg and the construction and embodied factors in g. Using grams consistently avoids thousand-fold errors from mixed units. Convert to tonnes once, at the final step.

Each release shows its provider table here. The values are those of the [CAIEC report](https://reports.sustainableaigroup.com/ai-emissions/) for that release.

Google differs from the default values in two places, both because its models are served on TPUs: host uplift 1.43 is Google's own production measurement for Gemini serving (CAIEC §5.2), and embodied intensity 145 g/kWh comes from Google's TPU life-cycle assessment for TPU v6e machines (CAIEC §7). The amazon, microsoft and cursor rows serve open-weight models (§2). The default row applies to any other provider, using GPU-served defaults. Flag every row that joins to default; for example, Grok models join it today.

A reference test case for checking an implementation end to end is in §7.

### 4.3 Model development factors

Model development consumes energy through training, experiments, failed runs, models that never ship, and research. For providers in the current tables, this exceeds the energy used to answer requests. Excluding it would materially understate the inventory. CAIEC allocates development energy with a ratio for each provider, applied to the inference accelerator energy you calculate (CAIEC §9).

The ratio belongs on the provider row because the evidence is reported at company level. Allocating it to individual models would require a breakdown that providers do not disclose and that cannot be audited.

| Field | Meaning |
| --- | --- |
| `dev_ratio` | Model development accelerator energy per unit of inference accelerator energy, for that provider |
| `dev_ratio_rel_sd` | Relative standard deviation on `dev_ratio`, carried as a fraction. Set to 0.00 in the current version: uncertainty in `dev_ratio` is covered by the systematic scenario analysis in CAIEC (§11.2) and is not added to the per-row uncertainty. The field is kept so a statistical value can be added later without a schema change |
| `dev_ratio_rung` | Evidence tier. 1 = provider disclosure, 2 = third-party reconstruction from published financial results, 3 = cross-provider proxy |
| `dev_idle_uplift` | Idle and provisioned-capacity uplift for the development chain |

The inference chain uses a 1.10 idle uplift for machines that are powered and provisioned but not serving, allowing providers to answer requests without queueing them. Development work is scheduled and does not need that standby capacity, so `dev_idle_uplift` is 1.00. The inference chain uses host_uplift × idle_uplift × pue; the development chain uses host_uplift × dev_idle_uplift × pue. Storing the development uplift as a table column keeps it visible and versioned and allows revisions without a code change.

Every other factor is shared. Host uplift, PUE, grid intensity, construction intensity and embodied intensity apply to both legs at the same values. Development compute runs on the same class of hardware in the same class of facility, and no evidence supports splitting them.

For open-weight models, the organization that built the model usually has no commercial relationship with you, so there is no purchase against which to allocate development energy. Apply the serving provider's `dev_ratio`; for a provider that only hosts models, it is effectively zero. Amazon, Microsoft and Cursor also build models, so their rows carry the sector-level ratio (1.5, rung 3). Measure the builder's training energy separately and report it as a quantified exclusion with its reason, as required by the GHG Protocol before omitting a source.

`dev_ratio` is reviewed quarterly. It describes a provider in a given year and may change as the provider's installed base and balance of development and inference compute evolve. Disclosure should improve as providers take on public reporting obligations.

### 4.4 Water factors

Water factors convert the same energies into freshwater consumption: water withdrawn and not returned to its source, mostly through evaporation. They are location-based only. Replenishment projects and other contractual instruments are not netted against the result.

| Field | Meaning |
| --- | --- |
| `CAIWC_version` | Version of the Closed AI Water Calculation |
| `wue_site_l_per_kwh_it` | Water consumed on site, mostly for cooling, per kWh of IT equipment energy |
| `wue_rung` | Evidence tier for the on-site factor. 1 = site figure, 2 = provider figure covering this capacity, 3 = default |
| `ewif_l_per_kwh` | Water consumed at power plants per kWh of electricity drawn by the facility |
| `ewif_rung` | Evidence tier for the generation factor. 1 = regional factor for the serving region, 2 = provider disclosure, 3 = default |
| `emb_water_l_per_kwh_accel` | Water used to manufacture the hardware, per accelerator kWh |
| `emb_water_rung` | Evidence tier for the embodied factors. 1 = provider figure, 2 = published data for this hardware class, 3 = proxy from another class |
| `aware_cf_onsite` | AWARE 2.0 scarcity factor where on-site water is used, in litres world-equivalent per litre |
| `aware_cf_generation` | AWARE 2.0 scarcity factor where power-plant water is used, in litres world-equivalent per litre |
| `emb_water_aware_l_eq_per_kwh_accel` | Scarcity-weighted manufacturing water per accelerator kWh, in litres world-equivalent |

Saline and reclaimed water count as zero. Every water factor applies to both legs at the same value, like the shared factors in §4.3. The development leg has no idle uplift, so its water follows its own IT and facility energies.

The scarcity factors weight each volume by water stress where the water is used (AWARE 2.0, non-agricultural, annual). A litre used where water is as scarce as the world average counts as 1 litre world-equivalent; a litre used in a more stressed basin counts as more. Embodied water has its own scarcity-weighted factor because hardware life-cycle assessments mostly publish manufacturing water in that form.

## 5. Calculation

The calculation has 6 steps for emissions and a seventh for water. Retain every intermediate value as an output column so each result can be traced through the calculation.

From Step 2 onward the chain runs twice, once over inference accelerator energy and once over model development accelerator energy. The two runs share every factor except the idle uplift. Both legs are carried as separate columns the whole way down and are combined only at Step 6.

**Step 1: accelerator energy.** The energy drawn by the AI chips themselves.

```
e_in  = energy_per_input_token_wh_mean
e_out = energy_per_output_token_wh_mean
r     = cache_price_ratio

accel_kwh_input_uncached = (uncached_input_tokens + cache_creation_input_tokens) × e_in / 1000
accel_kwh_input_cached   = cached_input_tokens × (r × e_in) / 1000
accel_kwh_output         = output_tokens × e_out / 1000

accel_energy_kwh = sum of the three
```

Count `cache_creation_input_tokens` at full input intensity. A cache read skips prefill computation and carries a reduced intensity. A cache write requires the model to process the tokens in full before storing the result. Providers price cache writes at or above the base input rate, supporting this treatment. Counting cache writes as uncached input reflects the computation performed.

**Step 1b: uncertainty.** Absolute standard deviation, in the same units.

```
accel_kwh_sd = ( (uncached_input_tokens + cache_creation_input_tokens) × sd_in
               + cached_input_tokens × (r × sd_in)
               + output_tokens × sd_out ) / 1000
```

Cache-read uncertainty scales by the same ratio as the mean, since cache-read energy is defined as a fixed multiple of input energy. Where the CLEER row has no standard deviation (open-weight models, §4.1), leave `accel_kwh_sd` null. Do not set it to zero: zero states that the estimate is exact, while null states that it was not estimated.

**Step 1c: model development accelerator energy.** Your allocated share of the energy the provider spent building the model.

```
dev_accel_energy_kwh = accel_energy_kwh × dev_ratio

dev_relative_sd  = (accel_kwh_sd / accel_energy_kwh) + dev_ratio_rel_sd
dev_accel_kwh_sd = dev_accel_energy_kwh × dev_relative_sd
```

The allocation basis is tokens. Your tokens are your share of the provider's output for the period, and `dev_ratio` expresses that provider's development energy against its own inference energy. Multiplying one by the other allocates development energy in proportion to your use of the service. That is the supplier-total-and-share method described in Box 8.2 of the Scope 3 Standard, with tokens as the production unit (CAIEC §9.2).

Add the 2 relative uncertainties. `dev_ratio` and the CLEER estimate both depend on assumptions about how a provider builds and serves its models, so independence cannot be assumed. Where the correlation structure is unknown, CAIEC uses the bounding case (§11.1), here the sum of the relative terms. The development leg therefore carries a wider band than inference, and the inventory footprint a wider band than either leg.

**Step 2: facility energy.** Scales chip energy up to whole-data-center energy.

```
facility_uplift_factor = host_uplift × idle_uplift × pue
facility_energy_kwh    = accel_energy_kwh × facility_uplift_factor

dev_facility_uplift_factor = host_uplift × dev_idle_uplift × pue
dev_facility_energy_kwh    = dev_accel_energy_kwh × dev_facility_uplift_factor
```

Each release shows here the uplift factors that result from its provider table.

**Step 3: operational emissions.** Electricity consumed, converted to carbon.

```
operational_gco2e_lb = facility_energy_kwh × grid_ci_gco2e_per_kwh
operational_gco2e_mb = operational_gco2e_lb

dev_operational_gco2e_lb = dev_facility_energy_kwh × grid_ci_gco2e_per_kwh (provider table value)
dev_operational_gco2e_mb = dev_operational_gco2e_lb
```

Location-based and market-based are equal because no provider currently supplies contractual renewable-energy documentation that covers the facility serving you, reaches you, and meets the GHG Protocol Scope 2 quality criteria. Both columns are provided so the distinction survives if that changes.

Model development uses the provider table grid factor even where a regional factor applies to the inference leg (§8), because development does not run in the region that served your requests.

**Step 4: data-center construction.** Building and plant, amortized. Applies to facility energy.

```
construction_gco2e     = facility_energy_kwh × construction_gco2e_per_kwh
dev_construction_gco2e = dev_facility_energy_kwh × construction_gco2e_per_kwh
```

**Step 5: embodied hardware.** Chip and server manufacturing, amortized. Applies to accelerator energy, not facility energy.

```
embodied_gco2e     = accel_energy_kwh × embodied_gco2e_per_kwh_accel
dev_embodied_gco2e = dev_accel_energy_kwh × embodied_gco2e_per_kwh_accel
```

Apply embodied intensity to accelerator energy. Embodied carbon attaches to the manufactured hardware; cooling and power-distribution overhead adds no hardware within this boundary. Applying the factor to facility energy would overstate embodied emissions by the full facility uplift.

**Step 6: total.**

```
inference_gco2e  = operational_gco2e_lb + construction_gco2e + embodied_gco2e
inference_kgco2e = inference_gco2e / 1000

development_gco2e  = dev_operational_gco2e_lb + dev_construction_gco2e + dev_embodied_gco2e
development_kgco2e = development_gco2e / 1000

inventory_kgco2e = inference_kgco2e + development_kgco2e

relative_sd           = accel_kwh_sd / accel_energy_kwh
inference_kgco2e_sd   = inference_kgco2e × relative_sd
development_kgco2e_sd = development_kgco2e × dev_relative_sd
inventory_kgco2e_sd   = inference_kgco2e_sd + development_kgco2e_sd

inventory_ratio = inventory_kgco2e / inference_kgco2e
```

Relative uncertainty passes through steps 2 to 5 unchanged, because every one of those steps multiplies by a fixed constant. When `accel_kwh_sd` is null, every standard deviation and relative SD on the row is null, including `dev_relative_sd` and `dev_accel_kwh_sd` from Step 1c. The central values are unaffected.

Every emissions total on an output row identifies its footprint. The field name `total` has been retired because it could refer to either the inference or inventory footprint and lead to mislabelled figures in downstream reports.

Carry `inventory_ratio` on each row so readers can convert between the 2 footprints. Its values in this release are under Two footprints.

**Step 7: water.** Applies where the joined provider row has a `CAIWC_version`; otherwise every water field is null. Each leg has 3 phases, each tied to the energy that drives it.

```
it_energy_kwh     = facility_energy_kwh / pue
dev_it_energy_kwh = dev_facility_energy_kwh / pue

water_onsite_l     = it_energy_kwh × wue_site_l_per_kwh_it
water_generation_l = facility_energy_kwh × ewif_l_per_kwh
water_embodied_l   = accel_energy_kwh × emb_water_l_per_kwh_accel

dev_water_onsite_l     = dev_it_energy_kwh × wue_site_l_per_kwh_it
dev_water_generation_l = dev_facility_energy_kwh × ewif_l_per_kwh
dev_water_embodied_l   = dev_accel_energy_kwh × emb_water_l_per_kwh_accel

inference_water_l   = water_onsite_l + water_generation_l + water_embodied_l
development_water_l = dev_water_onsite_l + dev_water_generation_l + dev_water_embodied_l
inventory_water_l   = inference_water_l + development_water_l

inference_water_l_sd   = inference_water_l × relative_sd
development_water_l_sd = development_water_l × dev_relative_sd
inventory_water_l_sd   = inference_water_l_sd + development_water_l_sd
```

On-site water uses IT energy because WUE is defined per kWh of IT equipment energy (ISO/IEC 30134-9); applied to facility energy it would be overstated by the PUE. Generation water uses facility energy because power plants supply all of the facility's electricity, cooling and losses included. Embodied water uses accelerator energy, as embodied carbon does in Step 5.

A scarcity-weighted result stands beside each volume:

```
water_onsite_scarcity_l_eq     = water_onsite_l × aware_cf_onsite
water_generation_scarcity_l_eq = water_generation_l × aware_cf_generation
water_embodied_scarcity_l_eq   = accel_energy_kwh × emb_water_aware_l_eq_per_kwh_accel

dev_water_onsite_scarcity_l_eq, dev_water_generation_scarcity_l_eq and
dev_water_embodied_scarcity_l_eq: the same on the development leg

inference_water_scarcity_l_eq   = sum of the 3 inference results
development_water_scarcity_l_eq = sum of the 3 development results
inventory_water_scarcity_l_eq   = inference_water_scarcity_l_eq + development_water_scarcity_l_eq
```

Never add a scarcity-weighted result to a volume, or compare the two: one measures water, the other its local scarcity. Water uncertainty comes from the energy estimate alone, as for emissions; the water factors add no term of their own. Label water figures inference or inventory footprint, as for emissions (Two footprints), and roll up their standard deviations as described under Uncertainty.

### Two footprints

Model development is a fixed cost: sending an additional request does not change it. Use the footprint that matches the reporting purpose below.

| Use | Which footprint | Reason |
| --- | --- | --- |
| Corporate GHG inventory | Inventory | An inventory shares fixed costs out across output. Development is part of what the provider spent in order to serve you |
| Cost and carbon telemetry, model choice | Inference | An engineer choosing between models needs the cost of one more request. Development energy does not move with that choice |
| CLEER public dashboard, model comparisons | Inference | The comparison is between models. A provider-level ratio would make two models look different for a reason that is not about either model |
| Supplier engagement and disclosure requests | Both | The gap between the two is the part of your footprint only the provider can reduce, and the part only the provider can evidence |

Use the inventory footprint for a corporate GHG inventory. The inference footprint measures a different boundary and supports decisions about request-level energy use and model choice.

Label every figure inference footprint or inventory footprint, including figures used in assurance files. Show `inventory_ratio` beside the inference figure so readers can convert between the 2.

Each release states here the share of development in the inventory footprint and the resulting `inventory_ratio`, from its provider table (CAIEC §10.2).

### Output fields

| Field | Step |
| --- | --- |
| `activity_date`, `tool`, `provider`, `model_name`, `product` | Pass-through |
| `activity_rung` | 1 on every row (direct token telemetry, CAIEC §3.1) |
| `cleer_model_id`, `proxy_confidence` | CLEER table |
| `crosswalk_method` (name, alias or fallback) | §3 |
| `cleer_version`, `CAIEC_version` | Reference tables |
| `accel_kwh_input_uncached`, `accel_kwh_input_cached`, `accel_kwh_output`, `accel_energy_kwh` | 1 |
| `accel_kwh_sd` | 1 |
| `dev_ratio`, `dev_ratio_rung`, `dev_accel_energy_kwh`, `dev_accel_kwh_sd`, `dev_relative_sd` | 1c |
| `facility_uplift_factor`, `facility_energy_kwh` | 2 |
| `dev_facility_uplift_factor`, `dev_facility_energy_kwh` | 2 |
| `grid_ci_rung`, `pue_rung` | Reference |
| `operational_gco2e_lb`, `operational_gco2e_mb` | 3 |
| `dev_operational_gco2e_lb`, `dev_operational_gco2e_mb` | 3 |
| `construction_gco2e` | 4 |
| `dev_construction_gco2e` | 4 |
| `embodied_gco2e` | 5 |
| `dev_embodied_gco2e` | 5 |
| `inference_kgco2e`, `inference_kgco2e_sd`, `relative_sd` | 6 |
| `development_kgco2e`, `development_kgco2e_sd`, `dev_relative_sd` | 6 |
| `inventory_kgco2e`, `inventory_kgco2e_sd`, `inventory_ratio` | 6 |
| `CAIWC_version`, `wue_rung`, `ewif_rung`, `emb_water_rung` | Reference |
| `it_energy_kwh`, `dev_it_energy_kwh` | 7 |
| `water_onsite_l`, `water_generation_l`, `water_embodied_l` | 7 |
| `dev_water_onsite_l`, `dev_water_generation_l`, `dev_water_embodied_l` | 7 |
| `inference_water_l`, `inference_water_l_sd`, `development_water_l`, `development_water_l_sd`, `inventory_water_l`, `inventory_water_l_sd` | 7 |
| `water_onsite_scarcity_l_eq`, `water_generation_scarcity_l_eq`, `water_embodied_scarcity_l_eq` | 7 |
| `dev_water_onsite_scarcity_l_eq`, `dev_water_generation_scarcity_l_eq`, `dev_water_embodied_scarcity_l_eq` | 7 |
| `inference_water_scarcity_l_eq`, `development_water_scarcity_l_eq`, `inventory_water_scarcity_l_eq` | 7 |
| `open_weight` | CLEER table |
| `data_center_region`, `grid_ci_gco2e_per_kwh` | Reference (records the grid factor applied, §8) |
| `data_quality_flags` | Validation |

### Uncertainty

Aggregation and reporting follow the uncertainty rules below.

We provide absolute standard deviations (`inference_kgco2e_sd`, `development_kgco2e_sd` and `inventory_kgco2e_sd`). Sum absolute SDs when aggregating daily rows to a month or tool; relative SDs cannot be added. Sum the corresponding emissions column, then calculate relative SD at the end:

```
rollup_sd_kg       = SUM(inference_kgco2e_sd)   -- linear sum, not root-sum-square
rollup_total_kg    = SUM(inference_kgco2e)
rollup_relative_sd = rollup_sd_kg / rollup_total_kg

-- identically, on its own columns, for the inventory footprint
rollup_inv_sd_kg = SUM(inventory_kgco2e_sd)
rollup_inv_kg    = SUM(inventory_kgco2e)
```

Water standard deviations (`inference_water_l_sd`, `development_water_l_sd` and `inventory_water_l_sd`) roll up the same way.

CAIEC uses a linear sum as the bounding case (§11.1). Combining uncertainties in quadrature would assume independent errors and produce a narrower band, but model estimates share methodology and calibration data. The linear sum avoids understating uncertainty under this assumption.

SUM skips nulls in SQL and in most data tools, so the rollup SD covers only rows that carry one. Record the share of the total it covers:

```
rollup_sd_coverage = SUM(inference_kgco2e WHERE inference_kgco2e_sd IS NOT NULL) / SUM(inference_kgco2e)
-- identically for the inventory footprint
```

State the coverage alongside the band when it is below 100%, and report no band when it is 0%.

Present the central estimate ± 1 SD and label the band as a standard deviation. Its coverage depends on correlations between model errors, which are not established. With perfectly correlated errors, the band is roughly a 68% range; with independent errors, the same absolute band is closer to 95–98%. Neither correlation assumption can be substantiated, so CAIEC describes how the bounding range is calculated and assigns no coverage percentage. For example:

- Report: "142.6 tCO₂e (± 51.4 tCO₂e, 1 standard deviation)"
- Avoid: "142.6 tCO₂e (68% confidence interval 91.2–194.0)"

Do not widen the band to 1.96 SD to imply 95% coverage. That percentage is unsupported and the apparent range would roughly double.

Include the footprint name in the label along with the uncertainty measure. For example, using illustrative values:

- Report: "Inventory footprint 342.2 tCO₂e (± 236.1 tCO₂e, 1 standard deviation), of which model development 199.6 tCO₂e"
- Alongside: "Inference footprint 142.6 tCO₂e (± 51.4 tCO₂e, 1 standard deviation)"
- Where coverage is below 100%: "Inference footprint 142.6 tCO₂e (± 51.4 tCO₂e, 1 standard deviation, quantified for 99.6% of the total)"
- Avoid: "342.2 tCO₂e" with no footprint named

The development band is wider because `dev_ratio` uses reconstructed spending and capacity data in place of measured energy. It carries the CLEER uncertainty plus the uncertainty in that ratio. Combining them in quadrature would assume independence that has not been established.

Report the central estimate and disclose uncertainty alongside it. Adding uncertainty to the estimate would double-count conservatism already built into factor selection.

**Publishing results.** Outputs can go into GHG inventories and other disclosures, presented at an aggregated level that does not reveal individual factor values. A per-model figure published next to its token count would let a reader back out the factor, so aggregate across models or publish one figure without the other. When you publish, cite the source, for example:

"AI energy and emissions estimates calculated using CLEER factors from Sustainable AI Group (Release CLEER-Text-MMYY)."

## 6. Request-based usage

This specification covers usage reported in tokens. A tool that reports requests or users without token counts, such as a chat assistant app or AI features in a productivity suite, needs an activity bridge table, which SAIG builds under a separate engagement. It replaces Step 1 for those rows and leaves Steps 1c to 7 and the output schema unchanged.

## 7. Validation

| Check | Rule | On failure |
| --- | --- | --- |
| Input identity | uncached + cached + cache_creation = input_tokens | Flag; do not correct |
| Total identity | input_tokens + output_tokens = total_tokens, after the mapping in §2 (for Google, input includes tool-use prompt tokens and output includes thinking tokens) | Flag; check the field mapping before correcting |
| Non-negative | All token, request and cost fields ≥ 0 | Flag |
| Hardware class | For closed models, CLEER table value equals the joined provider row's value. Open-weight rows join their serving provider and are not checked | Flag |
| Non-text usage | Audio, image and video usage fields are null or zero | Flag and exclude for now |
| Reasoning tokens | output_tokens includes reasoning or thinking tokens where the source reports them separately | Flag; add them before calculating |
| Coverage | Share of tokens *not* covered by CLEER-matched models | Should be under 0.1% |
| Default provider | Row joins to the default provider row | Flag |
| Development factors | Every provider row carries a dev_ratio and a dev_idle_uplift | Flag; do not default silently |
| Footprint identity | inference_kgco2e + development_kgco2e = inventory_kgco2e | Flag |
| Water factors | A provider row with a `CAIWC_version` has every water factor | Flag; leave that row's water fields null |
| Water identity | inference_water_l + development_water_l = inventory_water_l | Flag |
| Customer identifier | Every usage and output row carries a customer identifier | Flag |
| Alias uniqueness | Each alias appears on only one row and matches no cleer_model_id | Flag |
| Standard deviations | Closed-model rows (open_weight = FALSE) carry both SDs. Open-weight rows carry none | Flag |
| Grid factor | A row with data_center_region uses a regional factor at grid_ci_rung 1; a row without one uses the provider table value | Flag |

**Reference test case.** Run these three rows through your implementation and compare against the values below, rounded to four significant figures. All three rows carry 100,000,000 uncached input, 400,000,000 cached input, 50,000,000 cache creation input and 20,000,000 output tokens. The second row checks the tpu-served provider path, and the third checks an open-weight model joined on its serving provider, with null standard deviations. `cleer_reference.py --selftest` reproduces all three rows from `reference_case.json`, delivered with this release. Run the script on a sample of your own usage data to compare against your implementation row by row.

Each release gives here the expected values of the reference test case for its tables. They come with the licensed package, with the reference script that reproduces them.

## 8. Assumptions

Closed-model providers' usage data contains no data-center or region information, so 3 factors use documented defaults. Each has a defined route to replacement when better evidence becomes available.

PUE = 1.45 (rung 3) is the US data-center average used in Watershed's AI emissions framework, derived from LBNL (2024) (CAIEC §5.4). Purpose-built AI campuses can be more efficient; Google discloses 1.09. Frontier providers increasingly serve requests from contracted third-party capacity, however, whose efficiency is neither published by the operator nor covered by the provider's fleet reporting. Its efficiency cannot be verified, so the calculation retains the documented default.

Grid intensity = 640 gCO₂e/kWh (rung 4) is a lifecycle factor for natural-gas generation, blended across the technology mix of behind-the-meter generation ordered for US AI data centers (CAIEC §6.4). It is about 1.6× the 410 gCO₂e/kWh US lifecycle default it replaces. Every AI provider and hyperscaler in the provider table has documented exposure to behind-the-meter gas generation serving AI capacity (CAIEC §6.4). This generation sits outside the grid mix, so published grid factors do not describe it. Providers do not disclose what share of serving load uses it. Without that share, a blended factor cannot be supported; the calculation applies the gas factor unblended.

The gas factor is the largest source of conservatism in the calculation and the most likely to change. A provider can support a lower factor by disclosing generation data.

Grid intensity and PUE are table values, with the following evidence ladders:

```
grid intensity (inference leg):
  IF serving region disclosed        -> rung 1  regional grid factor
  ELIF provider fleet factor applies -> rung 2  provider disclosure
  ELIF documented on-site gas        -> rung 4  640 g/kWh   <- today
  ELSE                               -> rung 3  410 g/kWh

PUE:
  IF facility PUE disclosed          -> rung 1  site figure
  ELIF fleet PUE covers this capacity-> rung 2  provider figure
  ELSE                               -> rung 3  1.45        <- today
```

Where you hold region data (for example for Azure OpenAI deployments pinned to a region) and maintain your own grid factors, you can apply rung 1: populate `data_center_region` (§2) and use your regional factor in place of `grid_ci_gco2e_per_kwh` for the inference leg, with `grid_ci_rung` = 1. Use a location-based lifecycle factor (generation plus upstream fuel supply) to stay consistent with CAIEC §6.3. Usage without a confirmed region stays at the provider table value, and so does the development leg. No change to your join logic or output schema.

**Regional factors from SAIG (planned).** A later release will add an optional table of regional factors for the AI-serving regions of AWS, Azure and Google Cloud, keyed on `data_center_region` in the form given in §2. For each region it will give a location-based grid factor, a PUE where the provider reports one for that region or facility, and a generation water factor for the region's Electricity Maps zone. It will follow the same rules as your own regional factors:

- It applies only to rows with a confirmed region; all other rows keep the provider table values. A later release may add conservative factors for rows whose `inference_scope` is a geography.
- It applies to the inference leg; the development leg keeps the provider table values.
- Where the provider has documented on-site gas generation operating in that region's grid zone, the gas factor (rung 4) stays in place of the regional grid factor.
- Market-based results stay equal to location-based results unless the provider shows that contractual instruments cover the specific facility serving you.

The table will join on a field you already have and fill fields that are already in the output (`grid_ci_gco2e_per_kwh`, `grid_ci_rung`, `pue_rung`, `ewif_rung`), so it needs no change to your usage schema, join logic or output schema. Where you also hold your own regional factors, record in `data_quality_flags` which one you applied.

Model development ratio. Providers in scope do not disclose their split between development and inference compute, so `dev_ratio` also uses a default. The sector-level proxy of 1.5 is supported by 2 independent estimates: Epoch AI's financial reconstruction of Anthropic's 2025 compute spending and SemiAnalysis's allocation of frontier-lab accelerator capacity. They agree within 1.2% (CAIEC §9.3). The ratio is rung 2 for Anthropic, whose spending is reconstructed, and rung 3 for every other provider. Both sources measure money or capacity rather than energy, introducing 2 effects in opposite directions (CAIEC §9.6). Development compute has higher sustained utilization than inference and uses different contract terms, suggesting an energy ratio above 1.5 and an understated development estimate. Development hardware also runs at higher average power than assumed in the embodied factor, so applying that factor likely overstates development embodied emissions. Both limitations are disclosed without adjustment. The evidence ladder is:

```
dev_ratio:
  IF provider discloses split -> rung 1  provider disclosure
  ELIF reconstruction exists  -> rung 2  reconstructed           <- today (anthropic)
  ELSE                        -> rung 3  cross-provider proxy    <- today (all other providers)
```

A provider can replace the current development ratio by disclosing its development and inference split. Generation data can similarly replace the gas factor. You can request both disclosures from your providers.

Water factors use documented defaults for the same reason. On-site water uses the LBNL (2024) US data-center WUE, paired with the PUE default and used without conversion; for cooling towers LBNL's figure includes blowdown, so it errs high. Generation water uses the US annual electricity water intensity from [Electricity Maps](https://app.electricitymaps.com/docs/reference/sustainability/water-intensity): direct freshwater consumption per kWh consumed, with imports traced to the plants that generated them and net reservoir evaporation assigned to hydropower. The figure excluding hydropower is published alongside as a sensitivity, because the allocation of reservoir evaporation is debated. Embodied water has 2 factors with different boundaries. The volume factor is fab process water for the accelerator package (logic die, HBM stacks and interposer), from the foundry's reported water per wafer. The scarcity-weighted factor is the accelerator's manufacturing life-cycle result, which covers the whole supply chain, so it is not the volume multiplied by an AWARE factor. Both are amortized like embodied carbon, over 3 years at the average accelerator power in CAIEC §7.3. Neither covers the host server. The evidence ladders are:

```
on-site water:
  IF facility WUE disclosed           -> rung 1  site figure
  ELIF fleet WUE covers this capacity -> rung 2  provider figure
  ELSE                                -> rung 3  LBNL default

generation water:
  IF serving region disclosed         -> rung 1  Electricity Maps zone factor
  ELIF provider disclosure applies    -> rung 2  provider figure
  ELSE                                -> rung 3  US annual default

embodied water:
  IF provider discloses hardware water -> rung 1  provider figure
  ELIF data cover this hardware class  -> rung 2  published data   <- today (GPU-served)
  ELSE                                 -> rung 3  proxy            <- today (TPU-served, GPU factors x 1.61)
```

Carbon and water treat behind-the-meter gas differently. For carbon, gas generation is the conservative assumption, so the grid intensity default uses it. Most behind-the-meter gas technologies use little water, so for water the grid factor is the conservative assumption. Until providers disclose the share of serving load supplied on site, each metric takes its own conservative bound.

### Your own hardware data

You can replace `embodied_gco2e_per_kwh_accel` with product carbon footprint data from your own provider. Convert the per-machine footprint to an intensity per accelerator kWh as in CAIEC §7.3:

```
I_emb = M / (L × 8,760 × P_acc)
```

where M is embodied emissions per serving machine, L is service life in years and P_acc is average accelerator power in kW. The current values assume:

| | GPU-served | TPU-served |
| --- | --- | --- |
| Reference machine | HGX H100, 8 × H100 SXM | 8 × TPU v6e |
| Boundary | Baseboard × 3.62 host tray × 1.12 distribution | Full machine including transport |
| M | ≈5,325 kgCO₂e | ≈4,664 kgCO₂e |
| P_acc | 2.24 kW (40% of 5.6 kW tray TDP) | 1.22 kW (measured) |
| L | 3 years | 3 years |

Keep the host tray and distribution within the boundary, and apply the substituted value to both the inference and development legs. Blackwell-class hardware would raise GPU embodied intensity by about 20% (CAIEC §7.3). Record any substituted value and its source on the row, for example in `data_quality_flags`, so that `CAIEC_version` plus the substitution reproduces the result.

## 9. Versioning

Put 2 version strings on every calculated row, and a third on rows with water.

| String | Format | Changes when |
| --- | --- | --- |
| `cleer_version` | CLEER-Text-0926 | Any change to the model factor table: new or re-benchmarked model, revised intensity or standard deviation, revised cache ratio, revised alias |
| `CAIEC_version` | CAIEC-0926 | Any change to the provider factor table: a rung reassignment, a revised uplift or embodied factor, a new provider |
| `CAIWC_version` | CAIWC-1226 | Any change to the water factors in the provider factor table |

Store both version fields on every output row, as well as on the run. When a factor changes, these fields identify which historical rows would change and allow you to recalculate only those rows. You can then decide whether to restate the prior period.

Fields and calculation logic can change between releases as CLEER and CAIEC develop. A change that affects your integration is described in the Changelog and in an updated version of this specification, and prior releases stay usable for restating the periods they covered.

`dev_ratio`, `dev_ratio_rel_sd`, `dev_ratio_rung` and `dev_idle_uplift` are part of the provider factor table. Revising any of them changes `CAIEC_version`.

You decide when to move to a new release and whether to restate earlier periods, including periods previously calculated with another method.
