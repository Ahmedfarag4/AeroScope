"""Optional Groq parsing and deterministic local inference end to end."""
import os
import unittest
from unittest.mock import Mock

from AI_Agent.agent import Agent
from AI_Agent.ml.features import Scenario
from AI_Agent.ml.inference import predictor
from AI_Agent.tests.test_live import PacedProvider
from AI_Agent.tests.test_phase3 import INPUT


@unittest.skipUnless(os.getenv("AEROSCOPE_LIVE_MODEL_TEST") == "1", "Enable the real provider")
class LivePredictions(unittest.TestCase):
    def test_english_arabic_comparison_and_model_evaluation(self):
        reader = Mock()
        agent = Agent(PacedProvider(), reader)
        expected = predictor().score([Scenario.parse(INPUT)])
        for question, language in (
            ("Predict delay and cancellation risk for AA from ATL to LAX on 2015-11-12 at 08:30.", "en"),
            ("توقع احتمال التأخر والإلغاء للرحلة AA من ATL إلى LAX في 2015-11-12 الساعة 08:30.", "ar"),
        ):
            with self.subTest(question=question):
                answer = agent.ask(question)
                self.assertEqual((answer.status, answer.language), ("prediction", language), answer.text)
                self.assertEqual(answer.prediction["rows"], expected)
                print(f"PASS {language} historical prediction", flush=True)
        second = {**INPUT, "airline": "DL", "origin": "JFK", "destination": "SFO",
                  "flight_date": "2015-12-02", "departure_time": "13:45"}
        compare = agent.ask("Compare predicted risks for these two schedules: AA ATL to LAX on 2015-11-12 at 08:30; "
                            "DL JFK to SFO on 2015-12-02 at 13:45.")
        self.assertEqual(compare.status, "prediction", compare.text)
        self.assertEqual(compare.prediction["rows"], predictor().score([Scenario.parse(INPUT), Scenario.parse(second)]))
        scorecard = agent.ask("Show the selected model's evaluation results.")
        self.assertEqual(scorecard.prediction["kind"], "evaluation")
        self.assertEqual(scorecard.prediction["tasks"]["cancellation"]["test"]["rows"], 947202)
        reader.execute.assert_not_called()
        print("PASS two-scenario comparison and local model evaluation", flush=True)
