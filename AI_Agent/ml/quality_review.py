"""Bounded development diagnostics for the frozen models, using January–October only."""
import json
from time import perf_counter

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score, brier_score_loss

from .dataset import DATA, WORK
from .features import eligible_targets, matrix, partition, routes, train_sample
from .inference import predictor
from .train import raw_output, read_month, regression_scores


def date_ranges(frame):
    stages = partition(pd.to_datetime(frame["flight_date"]))
    if set(stages) != {"calibration", "decision"}:
        raise ValueError("Quality diagnostics accept October 2015 only.")
    return stages == "calibration", stages == "decision"


def operating_point(target, prob, cutoff):
    selected = prob >= cutoff
    positives = int(target[selected].sum())
    count = int(selected.sum())
    return {"cutoff": float(cutoff), "flagged": count, "true_positives": positives,
            "precision": positives / count if count else None, "recall": positives / int(target.sum()),
            "flagged_share": count / len(target)}


def calibration_metrics(actual, prob):
    boundaries = np.unique(np.quantile(prob, np.arange(1, 10) / 10))
    bins = np.searchsorted(boundaries, prob)
    error = sum(abs(float(np.sum(prob[bins == i] - actual[bins == i]))) for i in np.unique(bins)) / len(prob)
    return {"brier": float(brier_score_loss(actual, prob)), "mean_probability": float(np.mean(prob)),
            "prevalence": float(np.mean(actual)), "quantile_bin_error": error}


def interval(actual, prediction, low, high):
    err = actual - prediction
    lower, upper = np.broadcast_to(low, err.shape), np.broadcast_to(high, err.shape)
    return {"coverage": float(np.mean((err >= lower) & (err <= upper))),
            "below": float(np.mean(err < lower)), "above": float(np.mean(err > upper)),
            "mean_width_minutes": float(np.mean(upper - lower))}


def historical_features(snapshot, october, targets, decision):
    # Freeze outcomes at July 31, leaving all of August (and September) between source and scoring.
    reference = pd.concat([train_sample(read_month(month, snapshot)) for month in range(1, 8)], ignore_index=True)
    reference_targets = eligible_targets(reference)
    results = {}
    for task in ("cancellation", "duration"):
        observed = reference_targets[task]
        prior = float(np.nanmean(observed))
        valid = decision & np.isfinite(targets[task])
        actual = targets[task][valid]
        scores = {}
        for field in ("airline", "origin", "route"):
            source = routes(reference) if field == "route" else reference[field]
            groups = pd.DataFrame({"key": source, "outcome": observed}).groupby("key")["outcome"].agg(["sum", "count"])
            smoothed = (groups["sum"] + 100 * prior) / (groups["count"] + 100)
            destination = routes(october) if field == "route" else october[field]
            scores[field] = destination[valid].map(smoothed).fillna(prior).to_numpy(dtype=float)
        if task == "cancellation":
            results[task] = {name: float(average_precision_score(actual, value)) for name, value in scores.items()}
            results[task]["equal_weight_airline_origin_route"] = float(
                average_precision_score(actual, np.mean(list(scores.values()), axis=0))
            )
        else:
            scores["constant_mean"] = np.full(len(actual), prior)
            results[task] = {name: regression_scores(actual, value) for name, value in scores.items()}
    return results


def run():
    start = perf_counter()
    engine = predictor()
    snapshot = json.loads((DATA / "snapshot.json").read_text(encoding="utf-8"))
    october = read_month(10, snapshot)
    early, late = date_ranges(october)
    x, targets = matrix(october, engine.schema), eligible_targets(october)
    evidence = {"protocol": "Frozen shipped models; October 1–15 calibration and October 16–31 development diagnostics; July 31 historical feature cutoff.", "classification": {}}
    for task in ("delay", "cancellation"):
        meta = engine.manifest["tasks"][task]
        valid = late & np.isfinite(targets[task])
        actual = targets[task][valid]
        raw = raw_output(engine.models[task], x[valid], task)
        calibrated = expit(meta["calibration"]["scale"] * raw + meta["calibration"]["intercept"])
        result = {"rows": len(actual), "raw": calibration_metrics(actual, expit(raw)),
                  "locked": calibration_metrics(actual, calibrated),
                  "average_precision": float(average_precision_score(actual, calibrated))}
        if task == "cancellation":
            result["operating_points"] = {
                "locked_review": operating_point(actual, calibrated, meta["risk"]["review"]),
                "locked_high": operating_point(actual, calibrated, meta["risk"]["high"]),
                "fixed_1_percent": operating_point(actual, calibrated, .01),
                "fixed_2_percent": operating_point(actual, calibrated, .02),
            }
        evidence["classification"][task] = result
    a, b = early & np.isfinite(targets["duration"]), late & np.isfinite(targets["duration"])
    model = engine.models["duration"]
    y = targets["duration"][b]
    pred = raw_output(model, x[b], "duration")
    errors = targets["duration"][a] - raw_output(model, x[a], "duration")
    shift = float(np.mean(errors))
    offsets = engine.manifest["tasks"]["duration"]["interval_residual_offsets"]
    # Finite-sample absolute residual order statistic. Chronological drift can break exchangeability.
    rank = min(len(errors), int(np.ceil((len(errors) + 1) * .9)))
    width = float(np.partition(np.abs(errors), rank - 1)[rank - 1])
    bands = october["time_band"].fillna("").to_numpy()
    early_bands, late_bands = bands[a], bands[b]
    lower, upper = np.full(len(y), offsets[0]), np.full(len(y), offsets[1])
    for band in ("Night", "Morning", "Afternoon", "Evening"):
        group = errors[early_bands == band]
        if len(group) >= 200:
            lower[late_bands == band], upper[late_bands == band] = np.quantile(group, [.05, .95])
    evidence["duration"] = {
        "locked": regression_scores(y, pred), "early_october_mean_residual_shift_minutes": shift,
        "mean_shift": regression_scores(y, pred + shift),
        "dummy_median": regression_scores(y, np.full(len(y), engine.manifest["tasks"]["duration"]["dummy_prediction"])),
        "locked_interval": interval(y, pred, *offsets),
        "symmetric_absolute_residual_interval": interval(y, pred, -width, width),
        "departure_band_residual_interval": interval(y, pred, lower, upper),
    }
    del x
    evidence["frozen_historical_features"] = historical_features(snapshot, october, targets, late)
    evidence["seconds"] = round(perf_counter() - start, 3)
    output = WORK / "quality_review_october.json"
    output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    run()
