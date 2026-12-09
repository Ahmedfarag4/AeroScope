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
        "r.reason", "ARRIVAL_KPI_ELIGIBLE = 1 AND ARRIVAL_DELAY >= 15 AND r.minutes > 0",
        {
            "flights_with_reason": "COUNT_BIG(*)",
            "reported_minutes": "SUM(CAST(r.minutes AS bigint))",
            "avg_reported_minutes": "AVG(CAST(r.minutes AS decimal(19,6)))",
            "reported_share_pct": pct("SUM(CAST(r.minutes AS bigint))", "SUM(SUM(CAST(r.minutes AS bigint))) OVER ()"),
            "total_reported_minutes": "SUM(SUM(CAST(r.minutes AS bigint))) OVER ()",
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


def compile_query(plan, row_cap=100):
    keys = {"report", "metrics", "group_by", "filters", "sort", "direction", "limit"}
    if not isinstance(plan, dict) or plan.keys() - keys:
        raise InvalidPlan("Unknown query fields")
    report = plan.get("report", "performance")
    if not isinstance(report, str) or report not in {"performance", *REASONS}:
        raise InvalidPlan("Unknown report")
    options = METRICS.keys() | MOM if report == "performance" else REASONS[report][2]
    metrics = choices(plan.get("metrics"), options, 12, "metrics", minimum=1)
    dimensions = choices(plan.get("group_by", []), D_LAYOUT, 2, "dimensions")
    mom = MOM.intersection(metrics)
    if mom and dimensions != ["month"]:
        raise InvalidPlan("Month-over-month measures require grouping by month only")
    if report != "performance" and dimensions:
        raise InvalidPlan("Reason reports group by reason; use filters to narrow the scope")

    filters = plan.get("filters", {})
    if not isinstance(filters, dict) or filters.keys() - {*TEXT_FILTERS, "month", "date_from", "date_to"}:
        raise InvalidPlan("Unknown filter")
    predicates, params = [], []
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

    grouping = {name: D_LAYOUT[name] for name in dimensions}
    if report != "performance":
        expression, predicate, options = REASONS[report]
        grouping = {"reason": expression}
        if report == "delay_reasons":
            values = ", ".join(f"('{name}', {column})" for name, column in CAUSES.items())
            from_sql += f" CROSS APPLY (VALUES {values}) AS r(reason, minutes)"
        else:
            from_sql = f"FROM (SELECT CANCELLATION_REASON, CANCELLED, COUNT_BIG(*) OVER () AS all_flights {from_sql}{where}) AS scoped"
            where = ""
        where += (" AND " if where else " WHERE ") + predicate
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
    group_sql = " GROUP BY " + ", ".join(grouping.values()) if grouping else ""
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
    return Query(sql, tuple(params), limit)
