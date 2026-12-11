"""Load the local native model bundle and compute grounded scenario estimates."""
from functools import lru_cache
from hashlib import file_digest
import json
import logging
from threading import Lock
from time import perf_counter

import numpy as np
import pandas as pd

from ..config import event
from .dataset import WORK
from .features import CATEGORICAL, FEATURES, TASKS, Scenario, matrix


MODELS = WORK / "models"
VERSION = "aeroscope-2015-v1"


class ModelUnavailable(RuntimeError):
    pass


def local_file(directory, name, max_size):
    path = directory / name
    if path.resolve() != path or not path.is_file() or not 0 < path.stat().st_size <= max_size:
        raise ModelUnavailable("The AeroScope model bundle is missing or incomplete.")
    return path


def risk(probability, thresholds):
    if probability >= thresholds["high"]:
        return "high"
    return "elevated" if probability >= thresholds["review"] else "low"


def probability(margin):
    return float(np.exp(-np.logaddexp(0, -margin)))


class Predictor:
    def __init__(self, manifest, models):
        self.manifest = manifest
        self.models = models
        self.lock = Lock()

    @property
    def schema(self):
        return self.manifest["schema"]

    def score(self, scenarios):
        if not 1 <= len(scenarios) <= 3 or any(not isinstance(scenario, Scenario) for scenario in scenarios):
            raise ValueError("Expected one to three validated flight scenarios.")
        started = perf_counter()
        prepared = [scenario.schedule(self.schema["route_distance"]) for scenario in scenarios]
        x = matrix(pd.DataFrame(prepared), self.schema)
        output = [
            {
                "schedule": {**row, "flight_date": row["flight_date"].isoformat(),
                             "departure_time": scenario.departure_time.strftime("%H:%M")},
                "unseen": [feature for i, feature in enumerate(CATEGORICAL) if x[index, i] < 0],
                "tasks": {},
            }
            for index, (scenario, row) in enumerate(zip(scenarios, prepared, strict=True))
        ]
        with self.lock:
            for task in TASKS:
                meta = self.manifest["tasks"][task]
                shap = np.asarray(self.models[task].predict(x, pred_contrib=True, num_threads=1))
                if shap.shape != (len(output), len(FEATURES) + 1) or not np.isfinite(shap).all():
                    raise ModelUnavailable("The model did not return valid predictions.")
                for row, contributions in zip(output, shap, strict=True):
                    scale = 1 if task == "duration" else meta["calibration"]["scale"]
                    impacts = {name: float(value * scale) for name, value in zip(FEATURES, contributions[:-1], strict=True)}
                    factors = sorted(impacts.items(), key=lambda item: abs(item[1]), reverse=True)[:3]
                    margin = float(contributions.sum())
                    if task == "duration":
                        low, high = meta["interval_residual_offsets"]
                        prediction = {"value": margin, "interval": (margin + low, margin + high),
                                      "coverage": meta["test"]["empirical_90pct_coverage"]}
                    else:
                        value = probability(margin * scale + meta["calibration"]["intercept"])
                        prediction = {"value": value, "risk": risk(value, meta["risk"]), "thresholds": meta["risk"]}
                        if task == "cancellation":
                            prediction["holdout_review_precision"] = meta["test"]["precision"]
                    row["tasks"][task] = {**prediction, "factors": factors}
        event(logging.INFO, "local_prediction", scenarios=len(scenarios),
              duration_ms=round((perf_counter() - started) * 1000, 2))
        return output


def evaluation(manifest):
    """Avoid copying the training-only category vocabulary into an answer or model message."""
    return {task: {key: manifest["tasks"][task][key] for key in (
        "selected", "candidates", "selection_metric", "test", "gain", "inference", "model_bytes",
    )} for task in TASKS}


@lru_cache(maxsize=1)
def predictor():
    # There is deliberately no import/upload endpoint or model path supplied by requests.
    try:
        manifest_path = local_file(MODELS, "manifest.json", 2_000_000)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["version"] != VERSION or manifest["features"] != list(FEATURES) or set(manifest["tasks"]) != set(TASKS):
            raise ModelUnavailable("This model bundle is incompatible with the current app.")
        import lightgbm as lgb

        models = {}
        for task in TASKS:
            artifact = local_file(MODELS, task + ".txt", 10_000_000)
            evidence = manifest["tasks"][task]
            with artifact.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            if artifact.stat().st_size != evidence["model_bytes"] or digest != evidence["sha256"]:
                raise ModelUnavailable("A model file failed the local integrity check.")
            model = lgb.Booster(model_file=str(artifact))
            if model.feature_name() != list(FEATURES):
                raise ModelUnavailable("The saved model has an unexpected feature schema.")
            models[task] = model
        return Predictor(manifest, models)
    except (OSError, ValueError, KeyError, TypeError, ImportError, RuntimeError) as exc:
        if isinstance(exc, ModelUnavailable):
            raise
        raise ModelUnavailable("Run the documented local preparation and training commands.") from None
