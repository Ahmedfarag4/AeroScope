# Phase 3 model quality review

## Acceptance and data boundaries

The release meets the reproducibility and historical-analysis criteria as an **experimental** workspace. It retains the original three native models, preprocessing schema, calibration, thresholds, and test results. The quality review used the local read-only SQL snapshot and never opened November or December rows. Reproduce it with `python -m AI_Agent.ml.quality_review` after preparing the existing bundle. The published [October evidence](quality_review_october.json) contains aggregate metrics only.

The original split fits on sampled January–August schedules, chooses candidates on September, calibrates on October 1–15, sets decision thresholds on October 16–31, and evaluates locked models on November–December. The review confirmed output masks and label definitions against the compiler and model card. Cancellation uses scheduled flights with a known status. Both delay tasks use eligible, completed flights with an observed signed arrival delay. Inputs come from fields available before departure. Actual times, outcome flags, reasons and delay values are excluded from the feature matrix. The training-prevalence and training-median baselines use the same test populations as their models.

The October 16–31 window was already used for threshold development. Its results below are diagnostic development evidence. November–December is the previously reported holdout for the locked release. It cannot serve as a fresh acceptance set for a revised model after these results have been reviewed.

## Cancellation ranking and probability calibration

The holdout cancellation rate was **1.34%**. The locked review threshold flagged 198,210 of 947,202 flights, with 5,745 true positives. This yielded **2.90% precision**, **45.37% recall**, and **0.0302 average precision** versus **0.0134** for the prevalence baseline. The score provides some ranking information, while the low base rate and overlapping scores yield many false alarms at the F1-selected threshold.

| Pre-holdout cutoff | Late-October precision | Recall | Flights flagged |
| --- | ---: | ---: | ---: |
| Locked review, 0.748% | 1.50% | 10.78% | 12,959 |
| Locked high relative risk, 0.948% | 1.51% | 6.17% | 7,361 |
| Fixed 1% | 1.42% | 4.89% | 6,193 |
| Fixed 2% | 2.17% | 0.56% | 461 |

| Task | Late-October Brier, raw / calibrated | Late-October mean prediction, raw / calibrated / observed | Locked holdout Brier, raw / calibrated |
| --- | ---: | ---: | ---: |
| Arrival delay | 0.115014 / 0.109341 | 19.32% / 12.04% / 12.71% | 0.145050 / 0.147210 |
| Cancellation | 0.007271 / 0.007222 | 1.05% / 0.26% / 0.73% | 0.013451 / 0.013169 |

Late-October equal-frequency-bin calibration error improved for delay from 6.61 to 0.90 percentage points. For cancellation it rose from 0.41 to 0.47 percentage points. Cancellation's slightly better Brier score coexisted with mean underprediction. Brier measures overall probability error and can improve without improving every calibration diagnostic. Delay calibration improved in October and worsened on holdout, supporting an explicit caution about temporal drift. [Probability calibration reference](https://scikit-learn.org/stable/modules/calibration.html)

## Signed duration and prediction ranges

Holdout MAE was **19.32 minutes** versus **19.52** for the training-median dummy. RMSE was **41.45** versus **41.66 minutes**. The selected model had **R² −0.0238**. R² uses squared error relative to the observed test mean, whereas the fitted absolute-error objective targets a conditional median. The holdout residual median was −1.26 min, the mean was +7.66 min, and P95 was +66.55 min, which shows the asymmetric positive tail the schedule-only model captures poorly. Negative R² and the modest MAE gain both matter. [R² reference](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.r2_score.html)

Adding the mean early-October residual of **3.12 min** raised late-October R² from **−0.0082 to +0.0077** and lowered RMSE from **34.89 to 34.61 min**, while worsening MAE from **15.49 to 16.14 min**. The late-October training-median dummy MAE was 15.71 min. The shift changes the error tradeoff and was left out of the release.

| Nominal 90% interval | Late-October coverage | Above upper bound | Mean width |
| --- | ---: | ---: | ---: |
| Locked asymmetric residual quantiles | 90.15% | 5.49% | 63.86 min |
| Symmetric absolute-residual order statistic | 89.75% | 8.93% | 53.98 min |
| Residual quantiles by departure band | 90.14% | 5.59% | 63.61 min |

The locked interval used residual offsets of approximately −20.75 and +43.11 minutes. Its previously recorded holdout coverage was **85.38%**, and holdout residual P95 exceeded the upper offset. A coverage rate is a historical aggregate. Similar October coverage does not establish that either alternative would transfer to later months. Classical conformal coverage requires exchangeability, which is unverified for this temporal split. [Conformal inference under temporal shift](https://arxiv.org/abs/2106.00170)

## Bounded feature investigation and future validation

An offline comparison used smoothed airline, origin and directional-route outcomes frozen on July 31 with August and September excluded from their reference window. Unknown groups fall back to the reference mean. The equal-weight cancellation score achieved **0.01843** late-October average precision versus **0.01132** for the locked model in that same window. Smoothed duration means all exceeded **19.86 min MAE** there. The cancellation result supports a future as-of feature experiment, while the duration result gives no reason to promote those group means. The review took **49.56 seconds** and reused the existing models. It added neither a new artifact nor a new production scoring path.

A revised model should use a fresh, nonoverlapping temporal evaluation cohort with comparable labels and pre-departure feature availability. Freeze features, preprocessing, calibration, operating costs and evaluation criteria before accessing it. Verify actual outcome availability for each as-of cutoff, document changes in prevalence and airlines, and report calibration and subgroup coverage on the fresh cohort. The 2015 dataset has no later independent window after the already reviewed holdout.
