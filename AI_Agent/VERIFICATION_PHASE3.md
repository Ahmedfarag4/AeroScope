# Phase 3 implementation and verification

AeroScope AI adds a local Predictive Intelligence workspace and validated English and Arabic prediction tools for 2015 schedule scenarios. Phase 1 analytics and Phase 2 visualizations and exports share the same Streamlit app. Training and inference run in local Python. The provider parses explicitly supplied schedule fields.

```mermaid
flowchart LR
    SQL[Approved SQL view] --> Extract[Bounded reader extract]
    Extract --> Train[Chronological fit and evaluation]
    Train --> Bundle[Native LightGBM files and manifest]
    Form[Historical schedule form] --> Validate[Schedule input checks]
    Chat[English and Arabic chat] --> Plan[Validated prediction tool]
    Plan --> Validate
    Validate --> Inference[Local inference and explanations]
    Bundle --> Inference
    Inference --> UI[Estimates and evaluation dashboard]
```

## Data and leakage prevention

The existing contained reader extracted **5,819,079** dated rows from `bi.vw_PowerBI_Flights`. Fixed projections and bound weekly dates keep each read bounded. The connection retains the 25-second SQL statement timeout, role checks, and database permissions.

January–August supplied **489,757** sampled schedules. Identical schedule keys are sampled together, independent of outcomes. September selected configurations. October 1–15 calibrated classifier margins and estimated regression interval offsets. October 16–31 selected risk thresholds. Models, encoders, calibration and thresholds were locked before evaluating November–December.

Arrival delay classification and signed duration use **932,084** eligible completed holdout flights. Cancellation uses **947,202** scheduled holdout flights. The feature allowlist excludes actual flight times, delays, reasons, and all outcome flags. The scheduled departure bands were checked against the original preparation notebook. [Feature and outcome definitions](ml/MODEL_CARD.md)

## Model selection and held-out results

| Task | September dummy | September shallow LightGBM | September regular LightGBM | Selected |
| --- | ---: | ---: | ---: | --- |
| Delay average precision ↑ | 0.1300 | 0.1954 | 0.1946 | Shallow |
| Cancellation average precision ↑ | 0.0045 | 0.0191 | 0.0180 | Shallow |
| Duration MAE (minutes) ↓ | 15.7211 | 15.3978 | 15.2920 | Regular |

| November–December metric | Arrival delay | Cancellation |
| --- | ---: | ---: |
| Base rate | 17.95% | 1.34% |
| Accuracy | 53.11% | 78.95% |
| Precision | 22.48% | 2.90% |
| Recall | 65.82% | 45.37% |
| F1 | 0.3351 | 0.0545 |
| ROC-AUC | 0.6091 | 0.7005 |
| Average precision, model / dummy | 0.2427 / 0.1795 | 0.0302 / 0.0134 |
| Brier, model / dummy | 0.147210 / 0.147814 | 0.013169 / 0.013218 |
| TN / FP / FN / TP | 384,919 / 379,822 / 57,204 / 110,139 | 742,075 / 192,465 / 6,917 / 5,745 |

The validation thresholds trade accuracy for recall. On holdout, delay Brier was 0.145050 for raw probabilities and 0.147210 after October calibration. Cancellation Brier improved from 0.013451 to 0.013169. The holdout was used for evaluation only.

| Duration test metric | LightGBM | Dummy median |
| --- | ---: | ---: |
| MAE (min) | 19.32 | 19.52 |
| RMSE (min) | 41.45 | 41.66 |
| R² | −0.0238 | −0.0346 |

Residual P05/P50/P95 was −22.42/−1.26/66.55 minutes. The empirical interval covered 85.38% of holdout outcomes, below its nominal 90%. Calibration curves, subgroup MAE and bias, validation thresholds, training split sizes, and model digests are available in the [aggregate evidence](ml/evaluation_2015.json).

## Reproducibility and resource use

| Measurement | Observed |
| --- | ---: |
| Approved extraction | 118.753 s |
| Training, selection, calibration and test | 1,486.332 s wall time, including a host interruption during the first fit |
| Other individual candidate fits | 5.886–14.132 s |
| Peak process RSS during training | 488.1 MiB |
| Native model files combined | 821,605 bytes |
| Cold bundle load | 2.111 s |
| Warm inference for all three tasks and explanations | 9.519 ms median and 11.038 ms maximum over 25 runs |

The host exposed four logical CPUs and 7.82 GiB RAM. LightGBM used two threads and seed 2015. Native save and reload reproduced outputs to within 1e−12 on the reference scenario. The app loads from a fixed local path and checks each artifact's integrity and feature order. The raw extract, native models, and credentials stay outside Git. [Reproduction instructions](README.md#phase-3-predictive-intelligence)

## Application and regression checks

- The combined local suite passed 49 methods, including target boundaries, split dates, leakage exclusion, unseen categories, native integrity, malformed prediction inputs, bilingual chat, and the Streamlit predictive form. The revised bilingual dashboard navigation also passed its focused test.
- The complete Phase 2 live benchmark passed **7/7** with Groq and the dedicated reader. The original questions and reference plans were unchanged.
- The initial Phase 1 regression matched 32/33 after Groq rejected a native tool call for the historical mean delay among late arrivals. A second complete run passed that case and matched 32/33 after rejecting the delay-cause ranking plan. The planner now retries one native tool rejection with unchanged validation, and scopes delay-reason requests to the reason report. Both changes have named unit regressions.
- The next full run passed both earlier cases and matched 32/33 after rejecting a busiest-month plan. General read-only analysis now allows one repair attempt for an invalid plan. A regression test verifies that only the corrected plan can reach SQL.
- The final complete Phase 1 regression passed **33/33** through the dedicated database reader. Median response time was **1.105 s**, p95 was **1.895 s**, and the maximum was **4.573 s**, excluding deliberate provider pacing. The separate reader permission test passed with the unchanged 25-second statement timeout.
- Live Groq parsed the English and Arabic reference flight and the two-scenario comparison. All scores matched direct inference from the saved bundle. The evaluation request returned the recorded holdout metrics. The prediction requests issued no SQL reads.
- Edge verified the dark prediction form, TreeSHAP explanations, the cancellation and arrival-delay confusion matrices, Arabic labels and a 390-pixel viewport. Rendering only the active predictive view fixed an initially hidden evaluation chart. The final dark form rendered the three reference estimates in 4.493 s, and the arrival-delay evaluation rendered in light mode.

[Historical prediction form](screenshots/phase3-prediction.jpg) · [Arrival-delay model evaluation](screenshots/phase3-evaluation.jpg)

The staged Git audit checked all 110 tracked paths for current credentials, recognizable token patterns, and disallowed local artifacts. The original SQL, Python, data, Power BI, 18 README screenshots, and previous benchmark fixtures were preserved. The updated README links to 20 valid local images.

## Final model-quality acceptance

The review kept the November–December results, native models, and selected parameters frozen. October development diagnostics investigated the cancellation precision–recall tradeoff, raw and calibrated probabilities, duration bias, and alternative residual intervals. A July-frozen historical cancellation score showed a development-only ranking gain. The fixed late-October threshold experiments still gave low precision, and the duration experiments traded MAE for squared error or changed interval tail balance. The experimental warnings and measured limitations are visible in the English and Arabic workspace and prediction results. [Quality review and independent evaluation protocol](ml/QUALITY_REVIEW.md)

Nine focused Phase 3 test methods passed. Edge verified the experimental warnings, holdout precision and interval coverage captions, both themes, Arabic labels, and the narrow layout. The saved model digests and original evaluation metrics matched exactly. The historical live benchmark evidence above remains applicable to the preserved analytical paths.

## Limitations

These experimental models are intended for historical exploration only. Cancellation precision remains low, and duration improves MAE only marginally, with negative R². Feature attributions describe model behavior. The approved view carries the six-hour scheduled departure band and route distance. Exact scheduled arrival and elapsed minutes are unavailable through that view. Chat scoring requires explicitly stated 2015 dates and local times.
