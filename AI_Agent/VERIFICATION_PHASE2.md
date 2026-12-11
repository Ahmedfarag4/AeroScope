# Phase 2 implementation and verification

Phase 2 builds on the merged Phase 1 implementation and the restored Power BI galleries. Verification uses the historical 2015 US domestic dataset in `Depi_Flights`, local SQL Server Express, and the database-scoped `aeroscope_agent` reader. The live provider is Groq `openai/gpt-oss-120b`. The original 33 questions and reference results are unchanged.

## Implementation

| Module | Responsibility |
| --- | --- |
| `analytics.py`, `agent.py`, `database.py` | Allowlisted plans, signed delay histograms, exact delay statistics, and optional airport coordinates through the same reader |
| `insights.py` | Descriptive trends, adjacent-month changes, percentiles, Pearson correlation, Wilson intervals, IQR, MAD, Z-score, anomaly context, and recommendations |
| `charts.py` | Validated Plotly figures for categorical, chronological, distribution, relationship, and geographic data |
| `presentation.py`, `app.py` | Chat chart controls, KPI cards, statistical details, follow-ups, and downloads |
| `exports.py` | Formula-safe CSV, formatted Excel, chart PNG, and English and right-to-left Arabic PDF |
| `tests/test_phase2*.py` | Chart, statistics, export, live SQL, and live planning coverage |

Charts and reports consume verified analytical rows. The model receives the question and recent context, and produces a structured query plan. Allowlisted Python functions compute the derived analysis and chart specifications.

## Regressions and independent references

- The final isolated Phase 1 regression passed **33/33 (100%)** through the dedicated reader in one complete Groq run. Median response time was **1.210 s**, p95 was **4.063 s**, and the maximum was **7.643 s**, excluding deliberate API pacing. SQL statement timeout remained 25 seconds. Both the live benchmark method and the direct permissions test passed.
- The deterministic Phase 2 benchmark contains 37 named cases covering chart values, suitability, statistical calculations, and missing or incomplete results. Expectations come from the original SQL reference tables or independently calculated numerical examples. Additional tests cover SQL compiler validation, bilingual PDF, and CSV and Excel formula safety.
- Four dedicated-reader live SQL checks passed. Reported monthly data matched the historical reference. Signed 15-minute bins matched separate integer bucketing. Weighted delay P95 and sample deviation matched SQL Server `PERCENTILE_CONT` and `STDEV` on the same independent scope. Airport coordinates matched the known geographic reference.
- An early Phase 1 run matched 32/33. The live provider emitted an invalid plan for an explicit IATA-code comparison. A narrower validated schema now preserves the requested pair and canonical airline-code grouping. A subsequent run matched 31/33 during a provider response error and a SQL connection interruption. Both cases matched in the isolated acceptance run. Early Phase 2 checks found related planning failures on an Arabic airport map, exact delay stats, and a cancellation composition chart. The test questions and expected values were preserved during the repairs.
- All seven new Groq and SQL cases matched across the initial run and targeted rechecks. Scatter and correlation, the individual-delay histogram, the two-dimensional heatmap, and monthly anomaly planning passed initially. The repaired airport map, exact delay statistics, and cancellation-share donut passed on the targeted run. The filtered airport rollup uses the existing capped row-mode hint to reduce the memory needed for the lookup result.
- The 35 unit test methods passed. The original bilingual Streamlit regression passed through the dedicated reader. Edge browser verification submitted English and Arabic questions, examined the interactive charts and SQL, downloaded CSV, XLSX, PDF and PNG, checked the 390-pixel layout, and reset the conversation. The English browser response rendered its monthly plot in 6.875 seconds on that run.

[Dark monthly trend screenshot](screenshots/phase2-monthly-trend.jpg) · [Light Arabic heatmap screenshot](screenshots/phase2-arabic-heatmap.jpg)

## Final acceptance · December 11, 2026

All **7 of 7 Phase 2 live questions passed in one complete run** using Groq and the database-scoped `aeroscope_agent` reader. The run used the original questions and expected results. SQL statement timeout remained 25 seconds.

| Live case | Agent response |
| --- | ---: |
| Monthly volume and arrival-delay correlation | 3.725 s |
| Arabic origin-airport map | 12.523 s |
| Signed arrival-delay histogram | 5.677 s |
| Exact P95, sample deviation, and sample size | 6.364 s |
| Cancellation-reason composition | 1.035 s |
| Monthly airline heatmap | 5.740 s |
| Monthly cancellation-rate anomalies | 2.505 s |

Median agent response was **5.677 s**, with a range of **1.035–12.523 s**. These measurements exclude deliberate API pacing and the benchmark's separate reference, coordinate, and chart checks. The full suite took 87.760 s, including those checks and pacing.

The first acceptance attempt scored 6/7. The provider supplied flight and cancellation counts with the explicitly requested monthly cancellation rate, which could cause chart and analysis defaults to select a count. The planner now keeps the rate as the sole measure for that narrowly scoped request while preserving filters, explicitly requested measures, and additional groupings.

- Confirmed the earlier **37/37 deterministic cases**, **35 unit tests**, **four independent SQL checks**, and **33/33 complete Phase 1 live regression**. The final unit suite passed **37 methods** after the two new planning regressions were added.
- Reviewed both pages of each English and Arabic PDF. Verified the embedded charts and historical values. The downloaded CSV and Excel contained all 12 expected monthly counts, and the downloaded PNG decoded successfully.
- GitHub rendered all 18 README screenshots, including the 14 original Power BI images and both original AI Agent images. All original assets matched `main` byte for byte.
- The Git audit found no configured credential values, recognized token patterns, or disallowed local paths. At review, GitHub reported no unresolved threads, merge conflicts, or required reviews or checks.

## Export verification and stage timings

English and Arabic monthly reports were opened with pypdf and rendered page by page for visual inspection. Both were two pages and contained the chart, original values, methodology, and historical recommendations. Arabic headings, table reading order, ISO generation date, and signed changes were checked visually. A geographic chart also exported as a valid PNG.

| Stage | Observed sample |
| --- | ---: |
| SQL read, including role verification, 12 monthly rows | 1,924 ms |
| Descriptive statistics and correlation for the same rows | 0.52 ms |
| Plotly figure construction, first and subsequent figures | 641.13 and 31.64 ms |
| Static chart image through the local browser | 7.694 and 4.568 s |

These are local samples, not load-test percentiles. Static export starts a headless browser and runs when the user requests it.

## Security and limits

- The same statement timeout, 100-row default cap, approved views, bound SQL parameters, and read-only role checks apply. Airport lookups bind at most 100 validated codes. The original AeroScope analysis, Power BI files, screenshot galleries, and Phase 1 benchmark fixtures are preserved.
- CSV escapes cells that could begin a spreadsheet formula, and the Excel writer stores untrusted strings as literal text. Report text removes unsafe directional controls from displayed source text before shaping. The Git index audit covered all 96 tracked paths and found no current credential values or recognizable token patterns. Credentials and local verification artifacts stay outside Git.
- Reports and charts describe the returned data. A limited query can omit groups, and an individual-delay histogram uses fixed 15-minute bins. Missing values and small samples reduce what can be inferred. Anomaly flags and correlations are descriptive and cannot establish causation. One historical year cannot establish multi-year seasonality.
- Static chart export requires a compatible local Chromium browser, and Arabic PDF output requires an Arabic-capable TrueType font. Map rendering may depend on Plotly's basemap assets. See the [setup guide](README.md#phase-2-analysis-and-exports).
