from dataclasses import dataclass
from datetime import date
import re

FLIGHTS = "bi.vw_PowerBI_Flights"
AIRPORTS = "bi.vw_AeroScope_Airports"

ARR = "ARRIVAL_KPI_ELIGIBLE = 1"
DEP = "DEPARTURE_KPI_ELIGIBLE = 1"
LATE = f"{ARR} AND ARRIVAL_DELAY >= 15"


def count(condition):
    return f"COUNT_BIG(CASE WHEN {condition} THEN 1 END)"


def avg(column, condition="1 = 1"):
    return f"AVG(CASE WHEN {condition} THEN CAST({column} AS decimal(19,6)) END)"


def pct(numerator, denominator="COUNT_BIG(*)"):
    return f"CAST(100.0 * ({numerator}) / NULLIF({denominator}, 0) AS decimal(19,6))"


METRICS = {
    "flights": "COUNT_BIG(*)",
    "completed": count("FLIGHT_STATUS = 'Completed'"),
    "completion_pct": pct(count("FLIGHT_STATUS = 'Completed'")),
    "arrival_eligible": count(ARR),
    "on_time_arrivals": count(f"{ARR} AND ARRIVAL_DELAY < 15"),
    "delayed_arrivals": count(LATE),
    "arrival_delay_pct": pct(count(LATE), count(ARR)),
    "on_time_arrival_pct": pct(count(f"{ARR} AND ARRIVAL_DELAY < 15"), count(ARR)),
    "avg_arrival_minutes": avg("ARRIVAL_DELAY", ARR),
    "avg_late_arrival_minutes": avg("ARRIVAL_DELAY", LATE),
    "late_arrival_minutes": f"SUM(CASE WHEN {LATE} THEN CAST(ARRIVAL_DELAY AS bigint) END)",
    "early_arrivals": count(f"{ARR} AND ARRIVAL_DELAY < 0"),
    "early_arrival_pct": pct(count(f"{ARR} AND ARRIVAL_DELAY < 0"), count(ARR)),
    "departure_eligible": count(DEP),
    "on_time_departures": count(f"{DEP} AND DEPARTURE_DELAY < 15"),
    "delayed_departures": count(f"{DEP} AND DEPARTURE_DELAY >= 15"),
    "departure_delay_pct": pct(count(f"{DEP} AND DEPARTURE_DELAY >= 15"), count(DEP)),
    "on_time_departure_pct": pct(count(f"{DEP} AND DEPARTURE_DELAY < 15"), count(DEP)),
    "avg_departure_minutes": avg("DEPARTURE_DELAY", DEP),
    "avg_late_departure_minutes": avg("DEPARTURE_DELAY", f"{DEP} AND DEPARTURE_DELAY >= 15"),
    "cancelled": count("CANCELLED = 1"),
    "cancellation_pct": pct(count("CANCELLED = 1")),
    "diverted": count("DIVERTED = 1"),
    "diversion_pct": pct(count("DIVERTED = 1")),
    "arrival_60_plus": count(f"{ARR} AND ARRIVAL_DELAY >= 60"),
    "arrival_120_plus": count(f"{ARR} AND ARRIVAL_DELAY >= 120"),
    "arrival_60_plus_pct": pct(count(f"{ARR} AND ARRIVAL_DELAY >= 60"), count(ARR)),
    "arrival_120_plus_pct": pct(count(f"{ARR} AND ARRIVAL_DELAY >= 120"), count(ARR)),
    "airlines": "COUNT_BIG(DISTINCT AIRLINE)",
    "routes": "COUNT_BIG(DISTINCT ROUTE)",
    "origin_airports": "COUNT_BIG(DISTINCT ORIGIN_AIRPORT)",
    "destination_airports": "COUNT_BIG(DISTINCT DESTINATION_AIRPORT)",
    "avg_distance_miles": avg("DISTANCE"),
    "unresolved_origins": count("ORIGIN_AIRPORT_UNRESOLVED = 1"),
    "unresolved_destinations": count("DESTINATION_AIRPORT_UNRESOLVED = 1"),
}
D_LAYOUT = {
    "airline": "AIRLINE",
    "airline_name": "AIRLINE_NAME",
    "origin": "ORIGIN_AIRPORT",
    "destination": "DESTINATION_AIRPORT",
    "route": "ROUTE",
    "month": "MONTH(FLIGHT_DATE)",
    "quarter": "DATEPART(quarter, FLIGHT_DATE)",
    "season": "CASE WHEN MONTH(FLIGHT_DATE) IN (12,1,2) THEN 'Winter' "
              "WHEN MONTH(FLIGHT_DATE) BETWEEN 3 AND 5 THEN 'Spring' "
              "WHEN MONTH(FLIGHT_DATE) BETWEEN 6 AND 8 THEN 'Summer' ELSE 'Fall' END",
    "day_of_week": "DAY_OF_WEEK",
    "time_of_day": "TIME_OF_DAY",
    "origin_state": "o.STATE",
    "destination_state": "d.STATE",
}
DELAY_BINS = {
    "arrival_delay_bin": ("CAST(FLOOR(ARRIVAL_DELAY / 15.0) * 15 AS int)", f"{ARR} AND ARRIVAL_DELAY IS NOT NULL"),
    "departure_delay_bin": ("CAST(FLOOR(DEPARTURE_DELAY / 15.0) * 15 AS int)", f"{DEP} AND DEPARTURE_DELAY IS NOT NULL"),
}
D_LAYOUT.update({name: expression for name, (expression, _) in DELAY_BINS.items()})
DELAY_STATS = {
    "arrival_delay_statistics": ("ARRIVAL_DELAY", ARR),
    "departure_delay_statistics": ("DEPARTURE_DELAY", DEP),
}
DELAY_PERCENTILES = {f"delay_p{value}_minutes": value for value in (10, 25, 50, 75, 90, 95, 99)}
DELAY_STAT_METRICS = {"delay_sample", "delay_min_minutes", "delay_max_minutes", "delay_mean_minutes",
                      "delay_stddev_minutes", *DELAY_PERCENTILES}
TEXT_FILTERS = {
    "airline": r"[A-Z0-9]{2}",
    "origin": r"[A-Z0-9]{3,6}",
    "destination": r"[A-Z0-9]{3,6}",
    "route": r"[A-Z0-9]{3,6}-[A-Z0-9]{3,6}",
    "origin_state": r"[A-Z]{2}",
    "destination_state": r"[A-Z]{2}",
}
REASONS = {
    "delay_reasons": (
        "r.reason", LATE,
        {
            "flights_with_reason": "r.flights",
            "reported_minutes": "r.minutes",
            "avg_reported_minutes": "r.average_minutes",
            "reported_share_pct": pct("r.minutes", "SUM(r.minutes) OVER ()"),
            "total_reported_minutes": "SUM(r.minutes) OVER ()",
        },
    ),
    "cancellation_reasons": (
        "COALESCE(CANCELLATION_REASON, 'Unknown')", "CANCELLED = 1",
        {
            "cancelled": "COUNT_BIG(*)",
            "reason_share_pct": pct("COUNT_BIG(*)", "SUM(COUNT_BIG(*)) OVER ()"),
            "reason_cancellation_pct": pct("COUNT_BIG(*)", "MAX(all_flights)"),
        },
    ),
}
CAUSES = {
    "Air system": "AIR_SYSTEM_DELAY",
    "Security": "SECURITY_DELAY",
    "Airline": "AIRLINE_DELAY",
    "Late aircraft": "LATE_AIRCRAFT_DELAY",
    "Weather": "WEATHER_DELAY",
}
MOM = {"mom_arrival_delay_pp", "mom_flights_pct"}
SMALL_GROUPS = {"airline", "airline_name", "month", "quarter", "season"}
MEMORY_CAP = " OPTION (MAX_GRANT_PERCENT = 2)"
ROW_MODE_HINT = " OPTION (MAX_GRANT_PERCENT = 2, USE HINT ('DISALLOW_BATCH_MODE'))"


class InvalidPlan(ValueError):
    pass


@dataclass(frozen=True)
class Query:
    sql: str
    params: tuple
    limit: int


def choices(values, allowed, max_items, label, minimum=0):
    if (not isinstance(values, list) or not minimum <= len(values) <= max_items
            or any(not isinstance(v, str) or v not in allowed for v in values)
            or len(set(values)) != len(values)):
        raise InvalidPlan(f"Invalid {label}")
    return values


def delay_reason_source(from_sql, where):
    # Reduce the fact rows to one set of totals before unpacking the five reason columns.
    totals, rows = [], []
    for index, (reason, column) in enumerate(CAUSES.items()):
        condition = f"{column} > 0"
        totals.extend((
            f"{count(condition)} AS flights_{index}",
            f"SUM(CASE WHEN {condition} THEN CAST({column} AS bigint) END) AS minutes_{index}",
            f"{avg(column, condition)} AS average_{index}",
        ))
        rows.append(f"('{reason}', s.flights_{index}, s.minutes_{index}, s.average_{index})")
    return (f"FROM (SELECT {', '.join(totals)} {from_sql}{where}) AS s "
            f"CROSS APPLY (VALUES {', '.join(rows)}) AS r(reason, flights, minutes, average_minutes)")


def delay_statistics(report, metrics, from_sql, where, params, limit):
    column, eligible = DELAY_STATS[report]
    predicate = (" AND " if where else " WHERE ") + f"{eligible} AND {column} IS NOT NULL"
    # Rank the frequency table instead of sorting individual flights.
    prefix = (
        f"WITH frequency AS (SELECT {column} AS minutes, COUNT_BIG(*) AS frequency "
        f"{from_sql}{where}{predicate} GROUP BY {column}), "
        "positions AS (SELECT minutes, frequency, SUM(frequency) OVER () AS n, "
        "SUM(frequency) OVER (ORDER BY minutes ROWS UNBOUNDED PRECEDING) AS last_rank FROM frequency) "
    )
    total = "SUM(CAST(minutes AS float) * frequency)"
    squared = "SUM(CAST(minutes AS float) * minutes * frequency)"
    variance = f"({squared} - {total} * {total} / NULLIF(MAX(n), 0)) / NULLIF(MAX(n) - 1, 0)"
    options = {
        "delay_sample": "COALESCE(MAX(n), 0)",
        "delay_min_minutes": "MIN(minutes)",
        "delay_max_minutes": "MAX(minutes)",
        "delay_mean_minutes": f"CAST({total} / NULLIF(MAX(n), 0) AS decimal(19,6))",
        "delay_stddev_minutes": f"CAST(SQRT(CASE WHEN {variance} < 0 THEN 0 ELSE {variance} END) AS decimal(19,6))",
    }
    for name in DELAY_PERCENTILES.keys() & set(metrics):
        quantile = DELAY_PERCENTILES[name]
        rank = f"(1 + (n - 1) * 0.{quantile})"
        fraction = f"(MAX({rank}) - FLOOR(MAX({rank})))"
        lower = f"MAX(CASE WHEN FLOOR({rank}) BETWEEN last_rank - frequency + 1 AND last_rank THEN minutes END)"
        upper = f"MAX(CASE WHEN CEILING({rank}) BETWEEN last_rank - frequency + 1 AND last_rank THEN minutes END)"
        options[name] = f"CAST({lower} + ({upper} - {lower}) * {fraction} AS decimal(19,6))"
    projection = ", ".join(f"{options[name]} AS [{name}]" for name in metrics)
    return Query(f"{prefix}SELECT {projection} FROM positions{MEMORY_CAP}", tuple(params), limit)


def compile_query(plan, row_cap=100):
    keys = {"report", "metrics", "group_by", "filters", "sort", "direction", "limit"}
    if not isinstance(plan, dict) or plan.keys() - keys:
        raise InvalidPlan("Unknown query fields")
    report = plan.get("report", "performance")
    if not isinstance(report, str) or report not in {"performance", *REASONS, *DELAY_STATS}:
        raise InvalidPlan("Unknown report")
    if report == "performance":
        options = METRICS.keys() | MOM
    else:
        options = DELAY_STAT_METRICS if report in DELAY_STATS else REASONS[report][2]
    metrics = choices(plan.get("metrics"), options, 12, "metrics", minimum=1)
    dimensions = choices(plan.get("group_by", []), D_LAYOUT, 2, "dimensions")
    delay_bins = DELAY_BINS.keys() & set(dimensions)
    if delay_bins and (len(dimensions) != 1 or metrics != ["flights"]):
        raise InvalidPlan("A delay histogram requires one delay bin dimension and the flights count")
    mom = MOM.intersection(metrics)
    if mom and dimensions != ["month"]:
        raise InvalidPlan("Month-over-month measures require grouping by month only")
    if report != "performance" and dimensions:
        raise InvalidPlan("Reason reports group by reason; use filters to narrow the scope")

    filters = plan.get("filters", {})
    if not isinstance(filters, dict) or filters.keys() - {*TEXT_FILTERS, "month", "date_from", "date_to"}:
        raise InvalidPlan("Unknown filter")
    predicates, params = [], []
    if delay_bins:
        predicates.append(DELAY_BINS[dimensions[0]][1])
    for key, pattern in TEXT_FILTERS.items():
        if key not in filters:
            continue
        values = filters[key]
        if (not isinstance(values, list) or not 1 <= len(values) <= 10
                or any(not isinstance(v, str) or not re.fullmatch(pattern, v) for v in values)):
            raise InvalidPlan(f"Invalid {key} codes")
        marks = ", ".join("?" for _ in values)
        predicates.append(f"{D_LAYOUT[key]} IN ({marks})")
        params.extend(values)
    if "month" in filters:
        values = filters["month"]
        if (not isinstance(values, list) or not 1 <= len(values) <= 12
                or any(type(v) is not int or not 1 <= v <= 12 for v in values)):
            raise InvalidPlan("Invalid months")
        predicates.append(f"MONTH(FLIGHT_DATE) IN ({', '.join('?' for _ in values)})")
        params.extend(values)
    dates = []
    for key, operator in (("date_from", ">="), ("date_to", "<=")):
        if key not in filters:
            continue
        try:
            value = date.fromisoformat(filters[key])
        except (ValueError, TypeError):
            raise InvalidPlan("Invalid ISO date") from None
        if value.year != 2015:
            raise InvalidPlan("The dataset covers 2015 only")
        dates.append(value)
        predicates.append(f"FLIGHT_DATE {operator} ?")
        params.append(value)
    if dates != sorted(dates):
        raise InvalidPlan("Invalid date range")

    limit = plan.get("limit", row_cap)
    if type(limit) is not int or not 1 <= limit <= row_cap:
        raise InvalidPlan(f"Limit must be between 1 and {row_cap}")
    from_sql = f"FROM {FLIGHTS}"
    for name, alias, airport in (("origin_state", "o", "ORIGIN_AIRPORT"),
                                 ("destination_state", "d", "DESTINATION_AIRPORT")):
        if name in dimensions or name in filters:
            from_sql += f" LEFT JOIN {AIRPORTS} AS {alias} ON {alias}.IATA_CODE = {airport}"
    where = " WHERE " + " AND ".join(predicates) if predicates else ""
    if report in DELAY_STATS:
        if plan.get("sort", metrics[0]) not in metrics or plan.get("direction", "asc") not in ("asc", "desc"):
            raise InvalidPlan("Invalid sort")
        return delay_statistics(report, metrics, from_sql, where, params, limit)

    grouping = {name: D_LAYOUT[name] for name in dimensions}
    if report != "performance":
        expression, predicate, options = REASONS[report]
        grouping = {"reason": expression}
        if report == "cancellation_reasons" and "reason_cancellation_pct" in metrics:
            denominator = f"SELECT COUNT_BIG(*) AS all_flights {from_sql}{where}"
            from_sql += f" CROSS JOIN ({denominator}) AS totals"
            params *= 2  # The denominator's placeholders precede the outer WHERE.
        where += (" AND " if where else " WHERE ") + predicate
        if report == "delay_reasons":
            from_sql = delay_reason_source(from_sql, where)
            where = " WHERE r.flights > 0"
    else:
        options = METRICS

    selected = list(grouping) + metrics
    sort = plan.get("sort", selected[0])
    direction = plan.get("direction", "asc")
    if sort not in selected or direction not in ("asc", "desc"):
        raise InvalidPlan("Invalid sort")
    order = ", ".join([f"[{sort}] {direction.upper()}", *(f"[{key}]" for key in grouping if key != sort)])
    columns = [f"{expr} AS [{name}]" for name, expr in grouping.items()]
    columns += [f"{options[name]} AS [{name}]" for name in metrics if name not in mom]
    group_sql = " GROUP BY " + ", ".join(grouping.values()) if grouping and report != "delay_reasons" else ""
    prefix = ""
    projection = ", ".join(columns)
    source = f"{from_sql}{where}{group_sql}"
    if mom:
        columns += [f"{METRICS['arrival_delay_pct']} AS [base_rate]", "COUNT_BIG(*) AS [base_flights]"]
        prefix = f"WITH monthly AS (SELECT {', '.join(columns)} {source}) "
        previous = "LAG([month]) OVER (ORDER BY [month]) = [month] - 1"
        changes = {
            "mom_arrival_delay_pp": "[base_rate] - LAG([base_rate]) OVER (ORDER BY [month])",
            "mom_flights_pct": pct("[base_flights] - LAG([base_flights]) OVER (ORDER BY [month])",
                                   "LAG([base_flights]) OVER (ORDER BY [month])"),
        }
        projected = [f"CASE WHEN {previous} THEN {changes[n]} END AS [{n}]" if n in mom else f"[{n}]"
                     for n in selected]
        projection = ", ".join(projected)
        source = "FROM monthly"

    # In an ascending KPI ranking, keep groups with no measured value after defined results.
    if grouping and sort in metrics and direction == "asc":
        source = f"FROM (SELECT {projection} {source}) AS ranked"
        projection = ", ".join(f"[{name}]" for name in selected)
        order = f"CASE WHEN [{sort}] IS NULL THEN 1 ELSE 0 END, {order}"

    sql = f"{prefix}SELECT TOP ({limit + 1}) {projection} {source} ORDER BY {order}"
    bounded_airports = len(dimensions) == 1 and dimensions[0] in {"origin", "destination"} and dimensions[0] in filters
    if (report == "cancellation_reasons" or dimensions == ["route"] or bounded_airports
            or (metrics == ["routes"] and not dimensions)):
        # These rollups use less execution memory in row mode on the imported SQL Express dataset.
        sql += ROW_MODE_HINT
    elif report == "delay_reasons" or delay_bins or (dimensions and set(dimensions) <= SMALL_GROUPS):
        # These dimensions have few groups. Avoid the oversized batch-mode reservation
        # observed on SQL Express while keeping broader rollups on the optimizer's defaults.
        sql += MEMORY_CAP
    return Query(sql, tuple(params), limit)
