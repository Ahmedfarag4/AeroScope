"""Regressions for the historical training, native persistence, and predictive tools."""
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import lightgbm as lgb
import numpy as np
import pandas as pd

from AI_Agent.agent import Agent
from AI_Agent.ml import inference
from AI_Agent.ml.features import (
    FEATURES, TASKS, InvalidScenario, Scenario, eligible_targets, fit_schedule, matrix, partition, train_sample,
)
from AI_Agent.ml.inference import ModelUnavailable, probability, risk
from AI_Agent.tests.test_agent import reply


INPUT = {"airline": "AA", "origin": "ATL", "destination": "LAX", "flight_date": "2015-11-12", "departure_time": "08:30"}
SCHEDULE = pd.DataFrame({
    "flight_date": pd.to_datetime(["2015-01-03", "2015-02-04", "2015-03-05", "2015-08-31"]),
    "airline": ["AA", "AA", "DL", None], "origin": ["ATL", "ATL", "JFK", "JFK"],
    "destination": ["LAX", "LAX", "LAX", "LAX"], "time_band": ["Morning", "Evening", "Night", None],
    "distance": [1946, 1946, 2475, None],
    "arrival_delay": [14, 15, 800, -9], "cancelled": [False, False, True, False],
    "diverted": [False, False, False, True], "arrival_eligible": [True, True, True, True],
})


class FeatureTests(unittest.TestCase):
    def test_partitions_exclude_prior_and_future_years(self):
        dates = pd.Series(pd.to_datetime([
            "2014-12-31", "2015-08-31", "2015-09-01", "2015-10-15", "2015-10-16",
            "2015-10-31", "2015-11-01", "2015-12-31", "2016-01-01",
        ]))
        self.assertEqual(partition(dates).tolist(), [
            "invalid", "train", "selection", "calibration", "decision", "decision", "test", "test", "invalid",
        ])
        recent = SCHEDULE.assign(flight_date=date(2015, 11, 1))
        with self.assertRaises(ValueError):
            fit_schedule(recent)
        with self.assertRaises(ValueError):
            train_sample(recent)

    def test_target_boundary_and_conditional_regression(self):
        targets = eligible_targets(SCHEDULE)
        np.testing.assert_equal(targets["delay"], [0, 1, np.nan, np.nan])
        np.testing.assert_equal(targets["cancellation"], [0, 0, 1, 0])
        np.testing.assert_equal(targets["duration"], [14, 15, np.nan, np.nan])
        early = SCHEDULE.iloc[[0]].assign(arrival_delay=-12)
        self.assertEqual(eligible_targets(early)["duration"].item(), -12)

    def test_outcomes_and_extra_leakage_columns_do_not_reach_features(self):
        schema = fit_schedule(SCHEDULE)
        changed = SCHEDULE.assign(arrival_delay=700, diverted=True, cancelled=True,
                                  weather_delay=300, actual_departure_time=1430, cancellation_reason="A")
        np.testing.assert_equal(matrix(SCHEDULE, schema), matrix(changed, schema))
        self.assertEqual(schema["route_distance"]["ATL-LAX"], 1946)

    def test_unseen_codes_and_missing_distance_are_encoded_as_missing(self):
        schema = fit_schedule(SCHEDULE)
        unknown = Scenario.parse({**INPUT, "airline": "Z9", "origin": "ZZZ"})
        row = matrix(pd.DataFrame([unknown.schedule(schema["route_distance"])]), schema)[0]
        self.assertEqual(row[0], -1)
        self.assertEqual(row[1], -1)
        self.assertEqual(row[3], -1)
        self.assertTrue(np.isnan(row[-1]))
        self.assertTrue(np.isnan(matrix(SCHEDULE, schema)[-1, -1]))

    def test_prediction_validation_and_probability_boundaries(self):
        for fields in ({"flight_date": "2015-02-30"}, {"flight_date": "2026-01-01"}, {"departure_time": "24:30"},
                       {"destination": "ATL"}, {"distance": True}, {"origin": "ATL; DROP"}, {"sql": "SELECT 1"}):
            with self.subTest(fields=fields), self.assertRaises(InvalidScenario):
                Scenario.parse({**INPUT, **fields})
        self.assertEqual(Scenario.parse({**INPUT, "departure_time": "18:00"}).schedule({})["time_band"], "Evening")
        self.assertEqual((probability(-1000), probability(0), probability(1000)), (0, .5, 1))
        self.assertEqual([risk(p, {"review": .2, "high": .4}) for p in (.01, .2, .4)], ["low", "elevated", "high"])


class PredictionChatTests(unittest.TestCase):
    def setUp(self):
        self.provider, self.db, self.engine = Mock(), Mock(), Mock()
        self.engine.score.return_value = [{"verified_test_result": True}]
        self.agent = Agent(self.provider, self.db)

    def test_english_and_arabic_consume_only_the_validated_model_output(self):
        self.provider.complete.return_value = reply("predict_scenarios", scenarios=[INPUT])
        english = "Predict delay risk for AA ATL to LAX on 2015-11-12 at 08:30."
        arabic = "توقع احتمال التأخر للرحلة AA من ATL إلى LAX في ٢٠١٥-١١-١٢ الساعة ٠٨:٣٠."
        with patch("AI_Agent.ml.chat.predictor", return_value=self.engine):
            for question, language in ((english, "en"), (arabic, "ar")):
                with self.subTest(language=language):
                    result = self.agent.ask(question)
                    self.assertEqual((result.language, result.status), (language, "prediction"))
                    self.assertEqual(result.prediction["rows"], [{"verified_test_result": True}])
            followup = self.agent.ask("Explain the prediction", ((english, result),))
            self.assertEqual(followup.prediction, result.prediction)
        self.assertEqual(self.provider.complete.call_count, 2)
        self.db.execute.assert_not_called()
        self.provider.complete.return_value = reply("clarify", topic="metric")
        analytical = self.agent.ask("Explain monthly cancellation rates", ((english, result),))
        self.assertIsNone(analytical.prediction)
        self.assertEqual(self.provider.complete.call_count, 3)

    def test_missing_or_invented_schedule_is_never_scored(self):
        with patch("AI_Agent.ml.chat.predictor", return_value=self.engine):
            missing = self.agent.ask("Estimate the historical delay risk for AA from ATL to LAX.")
            self.assertEqual(missing.status, "clarify")
            self.provider.complete.assert_not_called()
            self.provider.complete.return_value = reply("predict_scenarios", scenarios=[{**INPUT, "departure_time": "16:00"}])
            invented = self.agent.ask("Predict AA ATL to LAX on 2015-11-12 at 08:30.")
            self.assertEqual(invented.status, "clarify")
            self.engine.score.assert_not_called()
        self.db.execute.assert_not_called()


class BundleTests(unittest.TestCase):
    def test_native_artifact_roundtrip_and_integrity_check(self):
        schema = fit_schedule(SCHEDULE)
        scenario = Scenario.parse(INPUT)
        source = matrix(pd.DataFrame([scenario.schedule(schema["route_distance"])]), schema)
        rng = np.random.default_rng(2015)
        training = np.tile(source, (64, 1))
        training[:, -1] = rng.integers(400, 3000, 64)
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            manifest = {"version": inference.VERSION, "features": list(FEATURES), "schema": schema, "tasks": {}}
            for task in TASKS:
                y = training[:, -1] / 100 if task == "duration" else (training[:, -1] > 1500).astype(float)
                data = lgb.Dataset(training, label=y, feature_name=list(FEATURES))
                artifact = root / f"{task}.txt"
                model = lgb.train({"objective": "regression" if task == "duration" else "binary",
                                   "num_threads": 1, "verbosity": -1, "min_data_in_leaf": 4}, data, num_boost_round=5)
                model.save_model(str(artifact))
                with artifact.open("rb") as stream:
                    digest = file_digest(stream, "sha256").hexdigest()
                manifest["tasks"][task] = {
                    "model_bytes": artifact.stat().st_size, "sha256": digest,
                    "calibration": {"scale": 1, "intercept": 0}, "risk": {"review": .2, "high": .4},
                    "interval_residual_offsets": [-15, 20], "test": {"empirical_90pct_coverage": .88, "precision": .25},
                }
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with patch.object(inference, "MODELS", root):
                inference.predictor.cache_clear()
                try:
                    engine = inference.predictor()
                    first = engine.score([scenario])
                    self.assertEqual(first, engine.score([scenario]))
                    for task in ("delay", "cancellation"):
                        self.assertTrue(0 <= first[0]["tasks"][task]["value"] <= 1)
                    self.assertEqual(len(first[0]["tasks"]["duration"]["factors"]), 3)
                    with (root / "delay.txt").open("ab") as target:
                        target.write(b"unexpected")
                    inference.predictor.cache_clear()
                    with self.assertRaises(ModelUnavailable):
                        inference.predictor()
                finally:
                    inference.predictor.cache_clear()


@unittest.skipUnless((inference.MODELS / "manifest.json").exists(), "Train the local Phase 3 model bundle")
class PredictiveWorkspaceTests(unittest.TestCase):
    def test_predictive_workspace_english_then_arabic(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        app.radio[0].set_value("Predictive Intelligence").run()
        self.assertFalse(app.exception)
        submit = next(button for button in app.button if button.label == "Estimate historical risk")
        submit.click().run()
        self.assertFalse(app.exception)
        self.assertIn("Experimental 2015 models", app.warning[0].value)
        self.assertTrue(any("coverage" in note.value for note in app.caption))
        self.assertTrue(any("Holdout review precision" in note.value for note in app.caption))
        self.assertEqual(len(app.metric), 3)
        self.assertIn("Cancellation", [metric.label for metric in app.metric])
        language = next(widget for widget in app.selectbox if widget.label == "Language · اللغة")
        language.set_value("ar").run()
        self.assertFalse(app.exception)
        self.assertIn("الإلغاء", [metric.label for metric in app.metric])
        self.assertIn("نماذج تجريبية", app.warning[0].value)
        app.radio(key="predictive_view").set_value("evaluation").run()
        self.assertFalse(app.exception)
        self.assertIn("ROC AUC", [metric.label for metric in app.metric])
