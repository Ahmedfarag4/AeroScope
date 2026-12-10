"""Deterministic statistics over the rows of a verified analytical result."""
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite, sqrt
import statistics as stats

from .analytics import D_LAYOUT


TIME = {"month", "quarter"}
DIMENSIONS = set(D_LAYOUT) | {"reason"}
PROPORTIONS = {
    "arrival_delay_pct": ("delayed_arrivals", "arrival_eligible"),
    "on_time_arrival_pct": ("on_time_arrivals", "arrival_eligible"),
    "departure_delay_pct": ("delayed_departures", "departure_eligible"),
    "on_time_departure_pct": ("on_time_departures", "departure_eligible"),
    "cancellation_pct": ("cancelled", "flights"),
}


def tr(language, en, ar):
    return ar if language == "ar" else en


def number_value(value):
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        numeric = float(value)
        if isfinite(numeric):
            return numeric
    return None


def percentile(sorted_values, probability):
    """Linear interpolation using zero-based position (n - 1) × p."""
    position = (len(sorted_values) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


@dataclass(frozen=True)
class Anomaly:
    group: tuple
    value: float
    baseline: float
    lower: float
    upper: float
    method: str


@dataclass(frozen=True)
class Summary:
    metric: str
    count: int
    missing: int
    mean: float | None
    median: float | None
    stdev: float | None
    p10: float | None
    p90: float | None
    minimum: tuple | None
    maximum: tuple | None
    anomalies: tuple
    trend: tuple | None


def detect_anomalies(observations, method="iqr"):
    values = sorted(value for _, value in observations)
    if method == "iqr" and len(values) >= 8:
        baseline = stats.median(values)
        q1, q3 = (percentile(values, p) for p in (.25, .75))
        width = 1.5 * (q3 - q1)
        lower, upper = q1 - width, q3 + width
    elif method == "mad" and len(values) >= 8:
        baseline = stats.median(values)
        width = 3.5 * 1.4826 * stats.median(abs(value - baseline) for value in values)
        lower, upper = baseline - width, baseline + width
    elif method == "z" and len(values) >= 20:
        baseline, sigma = stats.mean(values), stats.stdev(values)
        if not sigma or abs(stats.mean(((value - baseline) / sigma) ** 3 for value in values)) > 1:
            return ()
        width = 3 * sigma
        lower, upper = baseline - width, baseline + width
    else:
        return ()
    if not width:
        return ()
    return tuple(Anomaly(group, value, baseline, lower, upper, method)
                 for group, value in observations if value < lower or value > upper)


def summarize(result, metric, method="iqr"):
    metric_index = result.columns.index(metric)
    dimensions = tuple(i for i, name in enumerate(result.columns) if name in DIMENSIONS)
    observations = []
    for row in result.rows:
        value = number_value(row[metric_index])
        if value is not None:
            observations.append((tuple(row[i] for i in dimensions), value))
    values = sorted(value for _, value in observations)
    missing = len(result.rows) - len(values)
    if not values:
        return Summary(metric, 0, missing, None, None, None, None, None, None, None, (), None)
    ordered_time = len(dimensions) == 1 and result.columns[dimensions[0]] in TIME
    trend = None
    chronological = [(group, value) for group, value in observations if group and type(group[0]) is int]
    if ordered_time and not result.truncated and len(chronological) > 1:
        first, last = min(chronological), max(chronological)
        difference = last[1] - first[1]
        relative = 100 * difference / first[1] if first[1] > 0 else None
        trend = first, last, difference, relative
    return Summary(
        metric, len(values), missing, stats.mean(values), stats.median(values),
        stats.stdev(values) if len(values) > 1 else None,
        percentile(values, .1), percentile(values, .9),
        min(observations, key=lambda item: item[1]), max(observations, key=lambda item: item[1]),
        () if result.truncated else detect_anomalies(observations, method), trend,
    )


def correlation(result, x, y):
    if result.truncated or x == y:
        return None
    indices = result.columns.index(x), result.columns.index(y)
    pairs = [tuple(number_value(row[i]) for i in indices) for row in result.rows]
    complete = [(a, b) for a, b in pairs if a is not None and b is not None]
    if len(complete) < 3:
        return None
    left, right = zip(*complete)
    try:
        return stats.correlation(left, right), len(complete), len(pairs) - len(complete)
    except stats.StatisticsError:
        return None


def proportion_intervals(result, metric):
    """Compare two disjoint groups with sufficient observed events and complements."""
    measures = PROPORTIONS.get(metric)
    dimensions = [i for i, name in enumerate(result.columns) if name in D_LAYOUT]
    if (not measures or result.truncated or len(result.rows) != 2 or not dimensions
            or not set(measures).issubset(result.columns)):
        return None
    observed = []
    z = 1.95996398454
    for row in result.rows:
        group = tuple(row[i] for i in dimensions)
        events, sample = (row[result.columns.index(name)] for name in measures)
        if any(item is None for item in group) or type(events) is not int or type(sample) is not int:
            return None
        if min(events, sample - events) < 10:
            return None
        p = events / sample
        observed_rate = number_value(row[result.columns.index(metric)])
        if observed_rate is None or abs(observed_rate - 100 * p) > .005:
            return None
        scale = 1 + z**2 / sample
        center = (p + z**2 / (2 * sample)) / scale
        half_width = z * sqrt(p * (1 - p) / sample + z**2 / (4 * sample**2)) / scale
        observed.append((group, 100 * p, 100 * (center - half_width), 100 * (center + half_width)))
    low, high = sorted(observed, key=lambda row: row[1])
    if low[0] == high[0]:
        return None
    return low, high, low[3] < high[2]


def month_over_month(result, metric):
    if result.truncated or tuple(name for name in result.columns if name in DIMENSIONS) != ("month",):
        return ()
    month_index, metric_index = result.columns.index("month"), result.columns.index(metric)
    values = {row[month_index]: number_value(row[metric_index]) for row in result.rows if type(row[month_index]) is int}
    changes = []
    for month, value in sorted(values.items()):
        baseline = values.get(month - 1)
        if value is not None and baseline is not None:
            delta = value - baseline
            changes.append((month, baseline, value, delta, 100 * delta / baseline if baseline > 0 else None))
    return tuple(changes)


def monthly_changes(result, metric, method):
    changes = [((month - 1, month), difference) for month, _, _, difference, _ in month_over_month(result, metric)]
    return detect_anomalies(changes, method)


def formatted(value):
    if value is None:
        return "—"
    return f"{value:,.0f}" if int(value) == value else f"{value:,.2f}"


def group_name(group):
    return " / ".join(formatted(value) if isinstance(value, (int, float)) else str(value)
                      for value in group) if group else "2015"


def findings(summary, language):
    if not summary.minimum:
        return []
    low, high = summary.minimum, summary.maximum
    lines = []
    if summary.count == 1:
        lines.append(tr(language, f"Measured value {formatted(high[1])}.", f"القيمة المقاسة {formatted(high[1])}."))
    else:
        lines.append(tr(language, f"Lowest measured group {group_name(low[0])} ({formatted(low[1])}). "
                        f"Highest measured group {group_name(high[0])} ({formatted(high[1])}).",
                        f"أدنى مجموعة مقاسة {group_name(low[0])} ({formatted(low[1])}). "
                        f"أعلى مجموعة مقاسة {group_name(high[0])} ({formatted(high[1])})."))
    if summary.trend:
        first, last, change, relative = summary.trend
        delta_unit = " pp" if summary.metric.endswith("_pct") else ""
        delta = formatted(change) + delta_unit
        relative_text = f" ({formatted(relative)}%)" if relative is not None and not delta_unit else ""
        lines.append(tr(language, f"First to last measured period ({group_name(first[0])} to {group_name(last[0])}) "
                        f"changed by {delta}{relative_text}.",
                        f"التغير بين أول وآخر فترة مقاسة من {group_name(first[0])} إلى {group_name(last[0])} "
                        f"بلغ {delta}{relative_text}."))
    return lines


def recommendation(summary, language):
    if not summary.maximum:
        return ""
    adverse = ("delay" in summary.metric and not summary.metric.endswith("_bin")) or summary.metric.startswith("cancel")
    supportive = summary.metric.startswith(("on_time", "completion"))
    prioritized = summary.minimum if supportive else summary.maximum
    basis = f"{group_name(prioritized[0])} ({formatted(prioritized[1])})"
    if summary.count > 1 and (adverse or supportive):
        return tr(language, f"Prioritize {basis} for historical review. Compare its eligible-flight volume and peer "
                  "groups before attributing a cause or proposing a change.",
                  f"ابدأ المراجعة التاريخية بالمجموعة {basis}. قارن حجم الرحلات المؤهلة والمجموعات المماثلة "
                  "قبل استنتاج سبب أو اقتراح تغيير.")
    return tr(language, f"Use {basis} as a historical baseline and compare equivalent groups or periods "
              "before drawing an operational conclusion.",
              f"استخدم {basis} كخط أساس تاريخي وقارنه بمجموعات أو فترات مماثلة قبل استنتاج أثر تشغيلي.")
