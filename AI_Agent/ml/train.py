"""Train and score the AeroScope models without reading held-out months during selection."""
from contextlib import contextmanager
from hashlib import file_digest
import importlib.metadata
import json
import os
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import perf_counter

import lightgbm as lgb
import numpy as np
import pandas as pd
import psutil
from scipy.special import expit
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score,
    mean_absolute_error, precision_recall_curve, precision_score, r2_score, recall_score,
    roc_auc_score, root_mean_squared_error,
)

from .dataset import DATA, VIEW_ROWS, WORK
from .features import (
    CATEGORICAL, DECISION_MONTH, FEATURES, MODEL_MONTH, SAMPLE_MODULUS, TASKS, TEST_MONTHS, TRAIN_MONTHS,
    eligible_targets, fit_schedule, matrix, partition, train_sample,
)
from .inference import MODELS, VERSION


SEED = 2015
CANDIDATES = {"lightgbm_shallow": (9, 85), "lightgbm_regular": (24, 145)}
PERIODS = {
    "training": ["2015-01-01", "2015-08-31"], "selection": ["2015-09-01", "2015-09-30"],
    "calibration": ["2015-10-01", "2015-10-15"], "decision": ["2015-10-16", "2015-10-31"],
    "test": ["2015-11-01", "2015-12-31"],
}
FIT_OPTIONS = {"min_data_in_leaf": 90, "learning_rate": .08, "max_bin": 95, "seed": SEED,
               "deterministic": True, "force_col_wise": True, "num_threads": min(2, os.cpu_count() or 1)}


def sha256(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


@contextmanager
def memory_monitor():
    process = psutil.Process()
    peaks = {"rss_bytes": process.memory_info().rss, "minimum_system_available_bytes": psutil.virtual_memory().available}
    stop = Event()

    def measure():
        while True:
            peaks["rss_bytes"] = max(peaks["rss_bytes"], process.memory_info().rss)
            peaks["minimum_system_available_bytes"] = min(
                peaks["minimum_system_available_bytes"], psutil.virtual_memory().available,
            )
            if stop.wait(.2):
                return

    sampler = Thread(target=measure, daemon=True)
    sampler.start()
    try:
        yield peaks
    finally:
        stop.set()
        sampler.join()


def read_month(month, snapshot):
    frame = pd.read_parquet(DATA / f"2015-{month:02}.parquet", dtype_backend="pyarrow")
    dates = pd.to_datetime(frame["flight_date"])
    if len(frame) != snapshot["rows_by_month"][month - 1] or not dates.dt.month.eq(month).all():
        raise ValueError(f"Training snapshot month {month} failed its row/date check.")
    return frame


def raw_output(model, values, task):
    return model.predict(values, raw_score=task != "duration", num_threads=1)


def distribution(target, task):
    return {"rows": len(target)} if task == "duration" else {
        "rows": len(target), "positive": int(target.sum()), "negative": int(len(target) - target.sum()),
        "prevalence": float(np.mean(target)),
    }


def classifier_scores(target, probability, threshold):
    predicted = probability >= threshold
    observed, estimated = calibration_curve(target, probability, n_bins=10, strategy="quantile")
    return {
        **distribution(target, "classification"), "threshold": float(threshold),
        "accuracy": float(accuracy_score(target, predicted)), "precision": float(precision_score(target, predicted, zero_division=0)),
        "recall": float(recall_score(target, predicted, zero_division=0)), "f1": float(f1_score(target, predicted, zero_division=0)),
        "roc_auc": float(roc_auc_score(target, probability)), "average_precision": float(average_precision_score(target, probability)),
        "brier": float(brier_score_loss(target, probability)),
        "confusion": confusion_matrix(target, predicted, labels=[0, 1]).tolist(),
        "calibration": [{"predicted": float(pred), "observed": float(obs)} for obs, pred in zip(observed, estimated)],
    }


def regression_scores(target, prediction):
    errors = target - prediction
    return {
        "rows": len(target), "mae": mean_absolute_error(target, prediction), "rmse": root_mean_squared_error(target, prediction),
        "r2": r2_score(target, prediction), "residual_quantiles": np.quantile(errors, [.05, .5, .95]).tolist(),
        "residual_mean": float(errors.mean()),
    }


def fitted(task, name, x, y):
    leaves, rounds = CANDIDATES[name]
    # Independent runs use stable seed, categorical codes and fixed thread count.
    parameters = {
        "objective": "regression_l1" if task == "duration" else "binary",
        "metric": "l1" if task == "duration" else "average_precision",
        "num_leaves": leaves, "verbosity": -1, **FIT_OPTIONS,
    }
    valid = np.isfinite(y)
    data = lgb.Dataset(x[valid], label=y[valid], feature_name=list(FEATURES),
                       categorical_feature=list(CATEGORICAL))
    return lgb.train(parameters, data, num_boost_round=rounds)


def choose(task, train_x, train_y, selection_x, selection_y):
    keep = np.isfinite(selection_y)
    selection_x, selection_y = selection_x[keep], selection_y[keep]
    train_y_valid = train_y[np.isfinite(train_y)]
    baseline = float(np.median(train_y_valid) if task == "duration" else np.mean(train_y_valid))
    scoring = mean_absolute_error if task == "duration" else average_precision_score
    results = [{"model": "dummy_median" if task == "duration" else "dummy_prevalence",
                "selection_score": float(scoring(selection_y, np.full(len(selection_y), baseline)))}]
    best = None
    for name in CANDIDATES:
        started = perf_counter()
        model = fitted(task, name, train_x, train_y)
        seconds = perf_counter() - started
        raw = raw_output(model, selection_x, task)
        score = float(scoring(selection_y, raw))
        results.append({"model": name, "selection_score": score, "fit_seconds": round(seconds, 3)})
        criterion = -score if task == "duration" else score
        if best is None or criterion > best[0]:
            best = criterion, name, model
        print(f"{task}: {name} selection={score:.5f}, fit={seconds:.1f}s", flush=True)
    _, name, model = best
    return model, {
        "selected": name, "selection_metric": "mae" if task == "duration" else "average_precision",
        "candidates": results, "dummy_prediction": baseline,
        "training": distribution(train_y_valid, task), "selection": distribution(selection_y, task),
        "gain": {feature: float(gain) for feature, gain in zip(FEATURES, model.feature_importance("gain"))},
    }


def calibrate(model, task, evidence, x, y, stages):
    cal = (stages == "calibration") & np.isfinite(y)
    decision = (stages == "decision") & np.isfinite(y)
    cal_raw = raw_output(model, x[cal], task)
    decision_raw = raw_output(model, x[decision], task)
    evidence["calibration_population"] = distribution(y[cal], task)
    if task == "duration":
        bounds = np.quantile(y[cal] - cal_raw, [.05, .95])
        evidence["interval_residual_offsets"] = bounds.tolist()
        evidence["decision_validation"] = regression_scores(y[decision], decision_raw)
        return
    mapping = LogisticRegression(random_state=SEED).fit(cal_raw.reshape(-1, 1), y[cal])
    scale, intercept = float(mapping.coef_[0, 0]), float(mapping.intercept_[0])
    prob = expit(scale * decision_raw + intercept)
    precision, recall, thresholds = precision_recall_curve(y[decision], prob)
    denominator = precision[:-1] + recall[:-1]
    measure = np.divide(2 * precision[:-1] * recall[:-1], denominator,
                        out=np.zeros_like(thresholds), where=denominator > 0)
    low = float(thresholds[int(np.argmax(measure))])
    high = min(.999999, max(low + .002, float(np.quantile(prob, .90))))
    evidence.update(calibration={"scale": scale, "intercept": intercept}, risk={"review": low, "high": high},
                    decision_validation=classifier_scores(y[decision], prob, low))


def latency(model, row, task):
    observations = []
    raw_output(model, row, task)
    for _ in range(40):
        start = perf_counter()
        raw_output(model, row, task)
        observations.append((perf_counter() - start) * 1000)
    return {"median_ms": statistics.median(observations), "p95_ms": float(np.quantile(observations, .95))}


def group_errors(groups, actual, prediction):
    work = pd.DataFrame({"group": groups, "abs_error": np.abs(actual - prediction), "error": actual - prediction})
    summary = work.groupby("group").agg(rows=("error", "size"), mae=("abs_error", "mean"), bias=("error", "mean"))
    return summary.loc[summary["rows"] >= 100].sort_values("rows", ascending=False).head(15).reset_index().to_dict("records")


def score_test(models, evidence, schema, snapshot):
    observations = {task: [] for task in TASKS}
    for month in TEST_MONTHS:
        frame = read_month(month, snapshot)
        x = matrix(frame, schema)
        targets = eligible_targets(frame)
        for task in TASKS:
            keep = np.isfinite(targets[task])
            raw = raw_output(models[task], x[keep], task)
            extras = [frame[name].fillna("(missing)").to_numpy()[keep] for name in ("airline", "origin", "destination")] if task == "duration" else []
            observations[task].append((targets[task][keep], raw, *extras))
        del frame, x, targets
    for task in TASKS:
        actual, raw, *groups = [np.concatenate(parts) for parts in zip(*observations.pop(task))]
        metadata = evidence[task]
        baseline = np.full(len(actual), metadata["dummy_prediction"])
        if task == "duration":
            metrics = regression_scores(actual, raw)
            low, high = metadata["interval_residual_offsets"]
            metrics["empirical_90pct_coverage"] = float(np.mean((actual >= raw + low) & (actual <= raw + high)))
            metrics["by_group"] = {name: group_errors(group, actual, raw)
                                   for name, group in zip(("airline", "origin", "destination"), groups)}
            metrics["baseline"] = regression_scores(actual, baseline)
        else:
            calibration = metadata["calibration"]
            probability = expit(raw * calibration["scale"] + calibration["intercept"])
            metrics = classifier_scores(actual, probability, metadata["risk"]["review"])
            metrics["baseline"] = classifier_scores(actual, baseline, .5)
            metrics["uncalibrated_brier"] = float(brier_score_loss(actual, expit(raw)))
        metadata["test"] = metrics


def run():
    if MODELS.exists():
        raise FileExistsError(f"An existing validated bundle occupies {MODELS}. Archive it before retraining.")
    snapshot = json.loads((DATA / "snapshot.json").read_text(encoding="utf-8"))
    if snapshot["version"] != 1 or sum(snapshot["rows_by_month"]) != VIEW_ROWS:
        raise ValueError("The snapshot is missing the validated 2015 AeroScope population.")
    start = perf_counter()
    with memory_monitor() as memory:
        sample = pd.concat([train_sample(read_month(month, snapshot)) for month in TRAIN_MONTHS], ignore_index=True)
        schema = fit_schedule(sample)
        x_train, y_train = matrix(sample, schema), eligible_targets(sample)
        training_counts = sample.groupby(pd.to_datetime(sample["flight_date"]).dt.month).size().tolist()
        del sample
        selection = read_month(MODEL_MONTH, snapshot)
        x_selection, y_selection = matrix(selection, schema), eligible_targets(selection)
        del selection
        models, evidence = {}, {}
        for task in TASKS:
            models[task], evidence[task] = choose(task, x_train, y_train[task], x_selection, y_selection[task])
            test_row = x_selection[:1]
            evidence[task]["inference"] = latency(models[task], test_row, task)
        del x_train, y_train, x_selection, y_selection
        october = read_month(DECISION_MONTH, snapshot)
        stages = partition(pd.to_datetime(october["flight_date"]))
        x_october, y_october = matrix(october, schema), eligible_targets(october)
        del october
        for task in TASKS:
            calibrate(models[task], task, evidence[task], x_october, y_october[task], stages)
        del x_october, y_october, stages
        print("Models, calibration, and thresholds locked. Evaluating November–December.", flush=True)
        score_test(models, evidence, schema, snapshot)
        with TemporaryDirectory(dir=WORK, prefix="bundle-") as directory:
            target = Path(directory)
            for task in TASKS:
                file = target / f"{task}.txt"
                models[task].save_model(str(file))
                restored = lgb.Booster(model_file=str(file))
                np.testing.assert_allclose(raw_output(models[task], test_row, task),
                                           raw_output(restored, test_row, task), rtol=0, atol=1e-12)
                evidence[task].update(sha256=sha256(file), model_bytes=file.stat().st_size)
            manifest = {
                "version": VERSION, "features": list(FEATURES), "schema": schema, "tasks": evidence,
                "source": snapshot, "training_rows_by_month": training_counts, "sampling_modulus": SAMPLE_MODULUS,
                "seed": SEED, "total_seconds": round(perf_counter() - start, 3), "memory": memory,
                "periods": PERIODS, "fit_options": FIT_OPTIONS,
                "configurations": {name: {"leaves": values[0], "rounds": values[1]} for name, values in CANDIDATES.items()},
                "dependencies": {"python": sys.version.split()[0], **{name: importlib.metadata.version(name)
                                 for name in ("numpy", "pandas", "pyarrow", "lightgbm", "scikit-learn", "scipy")}},
            }
            (target / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
            target.replace(MODELS)
    print(f"Validated native bundle written to {MODELS}.", flush=True)


if __name__ == "__main__":
    run()
