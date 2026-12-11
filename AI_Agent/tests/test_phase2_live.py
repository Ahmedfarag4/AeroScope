"""Live SQL cross-checks and a paced Groq smoke benchmark for Phase 2 tools."""
from time import perf_counter
import unittest

from AI_Agent.agent import Agent
from AI_Agent.analytics import Query, compile_query
from AI_Agent.charts import chart_request, chart_spec, figure_for
from AI_Agent.insights import correlation, summarize
from AI_Agent.tests import test_live as live
from AI_Agent.tests.test_phase2 import MONTHLY


MONTHLY_PLAN = {"metrics": ["flights", "arrival_delay_pct"], "group_by": ["month"]}
BIN_PLAN = {"metrics": ["flights"], "group_by": ["arrival_delay_bin"], "filters": {"airline": ["AA"]}}
STATS_PLAN = {"report": "arrival_delay_statistics", "metrics": ["delay_p95_minutes", "delay_stddev_minutes", "delay_sample"],
              "filters": {"airline": ["AA"], "month": [2]}}
AIRPORT_PLAN = {"metrics": ["flights"], "group_by": ["origin"], "filters": {"origin": ["ATL", "JFK", "LAX"]}}
REASON_PLAN = {"report": "cancellation_reasons", "metrics": ["reason_share_pct"]}
HEAT_PLAN = {"metrics": ["flights"], "group_by": ["month", "airline"], "filters": {"airline": ["AA", "DL"]}}
ANOMALY_PLAN = {"metrics": ["cancellation_pct"], "group_by": ["month"]}


@unittest.skipUnless(live.ENABLED, "Set AEROSCOPE_LIVE_DB_TEST to reader or impersonate")
class Phase2LiveSQL(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live.LiveDatabaseTests.setUpClass()
        cls.db = live.LiveDatabaseTests.database

    def test_live_months_match_workbook_reference_and_analytics(self):
        result = self.db.execute(compile_query(MONTHLY_PLAN))
        live.compare_rows(self, result.rows, MONTHLY.rows)
        self.assertEqual(summarize(result, "flights").maximum, ((7,), 520718))
        self.assertEqual(correlation(result, "flights", "arrival_delay_pct")[1:], (12, 0))

    def test_delay_bins_match_independent_integer_bucketing(self):
        result = self.db.execute(compile_query(BIN_PLAN))
        expected = self.db.execute(Query("""
            SELECT TOP (100) integer_bin, COUNT_BIG(*)
            FROM (
                SELECT ((ARRIVAL_DELAY - (ARRIVAL_DELAY % 15 + 15) % 15)) AS integer_bin
                FROM bi.vw_PowerBI_Flights
                WHERE AIRLINE = ? AND ARRIVAL_KPI_ELIGIBLE = 1 AND ARRIVAL_DELAY IS NOT NULL
            ) AS delays GROUP BY integer_bin ORDER BY integer_bin
            OPTION (MAX_GRANT_PERCENT = 2)
        """, ("AA",), 100))
        self.assertEqual(result.rows, expected.rows)
        self.assertLess(result.rows[0][0], 0)

    def test_weighted_quantile_matches_direct_sql_percentile(self):
        result = self.db.execute(compile_query(STATS_PLAN))
        expected = self.db.execute(Query("""
            SELECT TOP (1)
                CAST(PERCENTILE_CONT(.95) WITHIN GROUP (ORDER BY ARRIVAL_DELAY) OVER () AS decimal(19,6)),
                CAST(STDEV(ARRIVAL_DELAY) OVER () AS decimal(19,6)), COUNT_BIG(*) OVER ()
            FROM bi.vw_PowerBI_Flights
            WHERE AIRLINE = ? AND FLIGHT_DATE >= ? AND FLIGHT_DATE < ?
                AND ARRIVAL_KPI_ELIGIBLE = 1 AND ARRIVAL_DELAY IS NOT NULL
            OPTION (MAX_GRANT_PERCENT = 2)
        """, ("AA", "2015-02-01", "2015-03-01"), 1))
        self.assertEqual(result.rows, expected.rows)

    def test_validated_airport_coordinates(self):
        positions = self.db.airport_coordinates(("ATL", "JFK", "LAX", "X'; DROP TABLE"))
        self.assertEqual(set(positions), {"ATL", "JFK", "LAX"})
        lat, lon = positions["ATL"]
        self.assertAlmostEqual(lat, 33.64, delta=.05)
        self.assertAlmostEqual(lon, -84.43, delta=.05)


@unittest.skipUnless(live.ENABLED and live.REAL_MODEL, "Enable both the live reader and live model")
class Phase2LiveModel(unittest.TestCase):
    def test_bilingual_phase2_planning_and_outputs(self):
        live.LiveDatabaseTests.setUpClass()
        database = live.LiveDatabaseTests.database
        agent = Agent(live.PacedProvider(), database)
        cases = (
            ("Plot the correlation between monthly flight volume and arrival delay rate in a scatter plot.",
             MONTHLY_PLAN, "scatter"),
            ("اعرض خريطة لعدد الرحلات حسب مطار المغادرة للرموز ATL وJFK وLAX في 2015.", AIRPORT_PLAN, "map"),
            ("Plot a histogram of signed arrival delay minutes for eligible AA flights.", BIN_PLAN, "histogram"),
            ("What are the 95th percentile, sample standard deviation, and sample size of arrival delay "
             "minutes for eligible AA arrivals in February 2015?", STATS_PLAN, "auto"),
            ("Create a donut chart showing the share of cancellations for each cancellation reason.",
             REASON_PLAN, "donut"),
            ("Create a heatmap of flight counts by month and airline for AA and DL.", HEAT_PLAN, "heatmap"),
            ("Find anomalies in monthly cancellation rates for 2015.", ANOMALY_PLAN, "auto"),
        )
        for question, plan, chart_type in cases:
            with self.subTest(question=question):
                expected = database.execute(compile_query(plan))
                started = perf_counter()
                answer = agent.ask(question)
                elapsed = perf_counter() - started
                self.assertEqual(answer.status, "ok", answer.text)
                self.assertEqual(set(answer.result.columns), set(expected.columns))
                order = [answer.result.columns.index(column) for column in expected.columns]
                actual = [tuple(row[i] for i in order) for row in answer.result.rows]
                live.compare_rows(self, sorted(actual), sorted(expected.rows))
                self.assertEqual(chart_request(question), chart_type)
                spec = chart_spec(answer.result, chart_type)
                if spec:
                    coords = database.airport_coordinates(("ATL", "JFK", "LAX")) if chart_type == "map" else None
                    rendered = figure_for(answer.result, spec, answer.language, coordinates=coords)
                    self.assertTrue(rendered.data)
                if chart_type == "scatter":
                    self.assertEqual(correlation(answer.result, "flights", "arrival_delay_pct")[1:], (12, 0))
                print(f"PASS {elapsed:.3f}s including pacing · {question}", flush=True)
