# AeroScope 2015 model card

## Intended use and populations

The three local models are experimental and intended for historical exploration of scheduled 2015 US domestic flight scenarios. They are unsuitable for operational decisions and current-flight forecasts. The prediction timestamp is the published schedule, before the flight departs. The app accepts a 2015 local date and scheduled departure time, and uses the corresponding six-hour band.

| Task | Label | Evaluated population |
| --- | --- | --- |
| Arrival delay classification | Observed signed arrival delay at least 15 minutes | Arrival-KPI eligible, non-cancelled and non-diverted, with an observed signed delay |
| Cancellation classification | Recorded cancellation flag | Scheduled flights with an observed cancellation flag |
| Arrival delay regression | Signed arrival delay in minutes | Same eligible population as delay classification. A negative estimate represents early arrival. The absolute-error objective estimates a conditional median. |

The scheduled cancellation probability and conditional delay estimates have different denominators. The same distinction applies to the confusion matrices and error measurements.

## Features and leakage audit

Extraction reads `bi.vw_PowerBI_Flights` over the existing contained reader using fixed SQL, bound weekly date ranges and a read cap of 180,000 rows per batch. The reported 5,819,079 rows match the source's monthly counts. Python separates outcomes from the feature frame before encoding. The airport codes are the existing historical mappings.

- **Schedule features** include airline, origin, destination, their directional pair, scheduled departure band, day of week, cyclical month coordinates, and route distance in miles. The source notebook derives the six-hour band from `SCHEDULED_DEPARTURE`. Day of week and month come from the scheduled local date. The inference form uses the training-sample median published distance for known routes when a distance was not supplied.
- **Excluded inputs** include flight status, cancellation and diversion flags, actual delays, actual departure and arrival times, delay and cancellation reasons, aircraft tail numbers, and eligibility flags. Outcomes and eligibility are used only to determine labels and evaluate their populations.
- **Unavailable in the approved view** are exact schedule clock times and scheduled elapsed time. No weather, traffic, or historical outcomes enter the feature matrix. Historical airline, airport and route aggregates would require dated outcome availability and a leakage-audited as-of join, which this experiment leaves out.
- **Missing and novel values** use LightGBM's missing-value routing. Airport and airline vocabularies and the 512 most frequent directional route categories are learned from the sampled January–August schedule rows. An unseen route can still use the available airport codes individually. The UI marks unavailable categories.

## Chronological validation and model selection

| Stage | Dates | Rows before eligibility filters | Use |
| --- | --- | ---: | --- |
| Population available for training | Jan 1–Aug 31 | 3,920,766 | Deterministic schedule-key sample of 489,757 rows, about one eighth |
| Selection | Sep 1–Sep 30 | 464,946 | Compare fixed dummy, shallow LightGBM and regular LightGBM configurations |
| Calibration | Oct 1–Oct 15 | See aggregate evidence | Fit logistic calibration on raw classifier margins. Estimate signed-duration residual quantiles. |
| Threshold setting | Oct 16–Oct 31 | See aggregate evidence | Choose classifier review thresholds. Compare the calibrated validation metrics. |
| Final holdout | Nov 1–Dec 31 | 947,202 | Evaluate locked models against the corresponding dummy predictions |

The schedule hash excludes outcomes, so identical schedule keys are sampled together. Sampling limits training memory on the 8 GiB host. September through December retain all rows in their respective eligible populations. The training sample preserves the observed imbalance, with 9,191 cancellations among 489,757 schedules. Selection uses September average precision for classification and September MAE for duration. Two fixed LightGBM configurations use 9 leaves and 85 rounds or 24 leaves and 145 rounds. The seed is 2015. Dummy probabilities use training prevalence and the dummy duration uses the training median.

The review threshold maximizes F1 on October 16–31. High risk uses the larger of the validation 90th-percentile probability and the review threshold plus 0.2 percentage points. The labels describe a relative model score and only support historical investigation. The duration interval adds October 1–15 residual P05/P95 to the point estimate. Its measured holdout coverage was **85.38%**, below the nominal 90%.

## Results and limitations

| Model | Held-out sample | Selected vs dummy on primary metric | Other holdout metrics |
| --- | ---: | --- | --- |
| Delay, shallow LightGBM | 932,084 | AP 0.2427 vs 0.1795 | ROC-AUC 0.6091, precision 0.2248, recall 0.6582, F1 0.3351 |
| Cancellation, shallow LightGBM | 947,202 | AP 0.0302 vs 0.0134 | ROC-AUC 0.7005, precision 0.0290, recall 0.4537, F1 0.0545 |
| Duration, regular LightGBM | 932,084 | MAE 19.32 vs 19.52 minutes | RMSE 41.45 minutes, R² −0.0238 |

These metrics support modest historical ranking, and the classifiers trade accuracy for recall at their validation thresholds. Cancellation precision remains low, and duration improves MAE by about 0.20 minutes over the dummy while retaining negative R². The holdout cancellation base rate was 1.34%. Seasonal and operational changes between the training months and holdout can affect calibration. The duration interval is empirical and its coverage can vary by subgroup. The models are limited to schedule-only historical analysis. [Full metrics, subgroup errors, and calibration tables](evaluation_2015.json)

The final acceptance review kept all models, thresholds, and holdout results frozen. Its October-only threshold, calibration, interval, and historical-rate diagnostics explain the weaknesses and record candidates for independent future testing. [Model quality review](QUALITY_REVIEW.md)

Global split gain summarizes the fitted trees. Individual TreeSHAP contributions explain the model output, and related features such as route and constituent airports may share attribution. Classification contributions are scaled to calibrated log-odds. Duration contributions are in minutes. These quantities describe model behavior and support no causal claim. [LightGBM categorical handling](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html) · [Probability calibration](https://scikit-learn.org/stable/modules/calibration.html)

## Reproduction and artifact trust

Follow the [local training instructions](../README.md#phase-3-predictive-intelligence). The model manifest records the version, schedule vocabulary, imputation behavior, fit options, thresholds, metrics, dependency versions and each native text artifact's hash. The app resolves a fixed local bundle directory and checks path, size, hash and feature order before loading the native LightGBM files. Train the bundle locally and keep the directory under your account. There is no serialized Python estimator import or model upload feature.

A fresh SQL extraction can return rows in a different physical order, which can affect LightGBM's bin sampling. The same cached snapshot, dependency versions and seed reproduce the experiment configuration. Native reload from the validated bundle reproduced its reference predictions.
