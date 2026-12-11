"""Deterministic visualization, statistics, safety and export regressions."""
import csv
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
import unittest
from zipfile import ZipFile

from AI_Agent.analytics import InvalidPlan, compile_query
from AI_Agent.charts import InvalidChart, chart_request, chart_spec, figure_for
from AI_Agent.database import Result
from AI_Agent.exports import csv_bytes, excel_bytes, pdf_bytes
from AI_Agent.insights import (
    correlation, detect_anomalies, findings, month_over_month, monthly_changes, percentile, proportion_intervals, summarize,
)


REFERENCE = Path(__file__).resolve().parents[2] / "SQL" / "Results"


def reference(file):
    with (REFERENCE / file).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t"))


MONTHS = reference("monthly_sql_results.tsv")
MONTHLY = Result(("month", "flights", "arrival_delay_pct"),
                 tuple((int(row["Month"]), int(row["Total Flights"]),
                        Decimal(row["Arrival Delay Rate (%)"])) for row in MONTHS), False)
CANCELLATIONS = Result(("reason", "cancelled"),
                       tuple((row["Code"], int(row["Cancelled Flights"]))
                             for row in reference("cancellation_reason_sql_results.tsv")), False)
GROUPS = Result(("month", "airline", "flights"), ((1, "AA", 10), (1, "DL", 20), (2, "AA", 30)), False)


class Phase2ChartBenchmark(unittest.TestCase):
    def test_chart_types_and_values(self):
        bins = Result(("arrival_delay_bin", "flights"), ((-15, 6), (0, 8), (15, 3)), False)
        airports = Result(("origin", "flights"), (("ATL", 30), ("JFK", 12), ("BAD", 7)), False)
        marks = {"ATL": (33.64, -84.43), "JFK": (40.64, -73.78)}
        cases = [
            ("automatic chronological line", MONTHLY, "auto", (), "scatter", "y", [row[1] for row in MONTHLY.rows]),
            ("vertical reason counts", CANCELLATIONS, "bar", (), "bar", "y", [48851, 25262, 15749, 22]),
            ("horizontal reason order", CANCELLATIONS, "horizontal", (), "bar", "y", ["B", "A", "C", "D"]),
            ("grouped month and airline", GROUPS, "grouped", (), "bar", "y", [10, 30]),
            ("stack monthly disjoint counts", GROUPS, "stacked", (), "bar", "y", [10, 30]),
            ("pie exact reason counts", CANCELLATIONS, "pie", (), "pie", "values", [48851, 25262, 15749, 22]),
            ("donut uses same partition", CANCELLATIONS, "donut", (), "pie", "labels", ["B", "A", "C", "D"]),
            ("scatter keeps aligned pairs", MONTHLY, "scatter", (), "scatter", "y", [float(row[2]) for row in MONTHLY.rows]),
            ("frequency histogram uses negative bins", bins, "histogram", (), "bar", "x", [-7.5, 7.5, 22.5]),
            ("group-value histogram", MONTHLY, "histogram", ("arrival_delay_pct",), "histogram", "x",
             [float(row[2]) for row in MONTHLY.rows]),
            ("box plot uses verified groups", CANCELLATIONS, "box", (), "box", "y", [48851, 25262, 15749, 22]),
            ("heatmap keeps missing group blank", GROUPS, "heatmap", (), "heatmap", "z", [[10, 30], [20, None]]),
            ("map omits unresolved coordinates", airports, "map", (), "scattergeo", "lat", [33.64, 40.64]),
        ]
        for name, result, kind, selected, trace_type, field, expected in cases:
            with self.subTest(question=name):
                figure = figure_for(result, chart_spec(result, kind, selected), coordinates=marks)
                self.assertEqual(figure.data[0].type, trace_type)
                observed = list(getattr(figure.data[0], field))
                self.assertEqual([list(row) for row in observed] if field == "z" else observed, expected)

    def test_unsuitable_charts_do_not_render(self):
        cases = [
            ("truncated pie", Result(CANCELLATIONS.columns, CANCELLATIONS.rows, True), "pie"),
            ("two units stacked", MONTHLY, "stacked"),
            ("negative pie", Result(("reason", "cancelled"), (("A", -1), ("B", 2)), False), "pie"),
            ("airport map on reason codes", CANCELLATIONS, "map"),
            ("scatter with a single measure", CANCELLATIONS, "scatter"),
            ("delay bin frequencies are unsuitable for box plots",
             Result(("arrival_delay_bin", "flights"), ((-15, 6), (0, 8)), False), "box"),
            ("arbitrary chart identifier", MONTHLY, "__import__"),
        ]
        for name, result, kind in cases:
            with self.subTest(question=name):
                with self.assertRaises(InvalidChart):
                    chart_spec(result, kind)

    def test_language_empty_and_singletons(self):
        with self.subTest(question="Arabic chart request"):
            self.assertEqual(chart_request("اعرض خريطة حرارية للرحلات"), "heatmap")
        with self.subTest(question="empty rows"):
            self.assertIsNone(chart_spec(Result(("month", "flights"), (), False), "auto"))
        with self.subTest(question="singleton KPI"):
            self.assertIsNone(chart_spec(Result(("flights",), ((5819079,),), False), "auto"))


class Phase2AnalyticsBenchmark(unittest.TestCase):
    def test_reference_based_statistics(self):
        summary = summarize(MONTHLY, "flights")
        cases = [
            ("monthly minimum", summary.minimum, ((2,), 429191)),
            ("monthly maximum", summary.maximum, ((7,), 520718)),
            ("month count", summary.count, 12),
            ("monthly mean", round(summary.mean, 6), round(5819079 / 12, 6)),
            ("first to last volume change", summary.trend[2], int(MONTHS[-1]["Total Flights"]) - 469968),
            ("percentile with interpolation", percentile([1, 2, 6, 10], .9), 8.8),
            ("missing rate excluded", summarize(Result(("month", "arrival_delay_pct"),
                                                     ((1, None), (2, Decimal("4.0"))), False),
                                                 "arrival_delay_pct").missing, 1),
            ("partial results ignore trend", summarize(Result(MONTHLY.columns, MONTHLY.rows, True), "flights").trend, None),
            ("missing Pearson pair",
             correlation(Result(("a", "b"), ((1, 3), (2, 6), (3, 9), (4, None)), False), "a", "b"), (1.0, 3, 1)),
            ("constant input Pearson", correlation(Result(("a", "b"), ((1, 2), (1, 4), (1, 6)), False), "a", "b"), None),
            ("anti-correlated series",
             correlation(Result(("a", "b"), ((1, 6), (2, 4), (3, 2)), False), "a", "b"), (-1.0, 3, 0)),
            ("short series has no flags", detect_anomalies([((1,), 1), ((2,), 999)], "iqr"), ()),
            ("constant series has no flags", detect_anomalies([((i,), 8) for i in range(12)], "mad"), ()),
            ("grounded extrema appear in findings", "429,191" in findings(summary, "en")[0], True),
        ]
        for name, observed, expected in cases:
            with self.subTest(question=name):
                self.assertEqual(observed, expected)

    def test_anomaly_baseline_and_missing_periods(self):
        sample = [(("group", i), i) for i in range(1, 9)] + [(("outlier",), 50)]
        anomaly, = detect_anomalies(sample)
        self.assertEqual((anomaly.group, anomaly.value, anomaly.baseline, anomaly.lower, anomaly.upper),
                         (("outlier",), 50, 5, -3, 13))
        self.assertEqual([flag.group for flag in detect_anomalies(sample, "mad")], [("outlier",)])
        self.assertEqual(detect_anomalies(sample * 3, "z"), ())
        series = tuple((i, 100 + i * i if i < 12 else 480) for i in range(1, 13) if i != 4)
        changes = monthly_changes(Result(("month", "flights"), series, False), "flights", "iqr")
        self.assertEqual([(flag.group, flag.value) for flag in changes], [((11, 12), 259)])
        adjacent = Result(("month", "flights"), ((1, 0), (2, 20), (4, 45), (5, 90)), False)
        self.assertEqual(month_over_month(adjacent, "flights"), ((2, 0, 20, 20, None), (5, 45, 90, 45, 100)))

    def test_wilson_comparison_requires_compatible_counts_and_complete_groups(self):
        columns = ("airline", "arrival_delay_pct", "delayed_arrivals", "arrival_eligible")
        rows = (("AA", 50, 50, 100), ("DL", 80, 80, 100))
        low, high, separated = proportion_intervals(Result(columns, rows, False), "arrival_delay_pct")
        self.assertTrue(separated)
        self.assertAlmostEqual(low[2], 40.38, places=2)
        self.assertAlmostEqual(high[2], 71.12, places=2)
        self.assertIsNone(proportion_intervals(Result(columns, rows, True), "arrival_delay_pct"))


class Phase2ExportTests(unittest.TestCase):
    def test_csv_and_excel_preserve_numbers_and_block_formulas(self):
        result = Result(("airline_name", "arrival_delay_pct", "avg_arrival_minutes"),
                        (("=1+1", Decimal("23.3512"), Decimal("-1.25")), ("\t@SUM(A1)", None, 0)), True)
        rows = list(csv.reader(StringIO(csv_bytes(result, "en").decode("utf-8-sig"))))
        self.assertEqual(rows[1], ["'=1+1", "23.3512", "-1.25"])
        self.assertEqual(rows[2], ["'\t@SUM(A1)", "", "0"])
        with ZipFile(BytesIO(excel_bytes(result, "ar"))) as workbook:
            xml = workbook.read("xl/worksheets/sheet1.xml")
            strings = workbook.read("xl/sharedStrings.xml")
            self.assertNotIn(b"<f>", xml)
            self.assertIn(b"rightToLeft", xml)
            self.assertIn(b"0.233512", xml)
            self.assertIn(b"-1.25", xml)
            self.assertIn(b"=1+1", strings)
            self.assertIn(b"TableStyleMedium2", workbook.read("xl/tables/table1.xml"))

    def test_bilingual_pdf_signatures(self):
        summary = summarize(MONTHLY, "flights")
        for language, question in (("en", "Monthly volume"), ("ar", "عدد الرحلات الشهري")):
            with self.subTest(language=language):
                document = pdf_bytes(MONTHLY, language, question, [summary])
                self.assertTrue(document.startswith(b"%PDF"))
                self.assertIn(b"/TrueType", document)

    def test_delay_bin_compiler_is_bounded_and_validated(self):
        query = compile_query({"metrics": ["flights"], "group_by": ["arrival_delay_bin"],
                               "filters": {"airline": ["AA"]}})
        self.assertIn("ARRIVAL_KPI_ELIGIBLE = 1", query.sql)
        self.assertIn("FLOOR(ARRIVAL_DELAY / 15.0)", query.sql)
        self.assertIn("TOP (101)", query.sql)
        self.assertEqual(query.params, ("AA",))
        for plan in (
            {"metrics": ["flights"], "group_by": ["arrival_delay_bin", "month"]},
            {"metrics": ["arrival_delay_pct"], "group_by": ["departure_delay_bin"]},
            {"metrics": ["flights"], "group_by": ["FLOOR(CANCELLED)"]},
            {"metrics": ["flights"], "group_by": ["arrival_delay_bin"], "filters": {"airline": ["AA'; DROP"]}},
        ):
            with self.assertRaises(InvalidPlan):
                compile_query(plan)
