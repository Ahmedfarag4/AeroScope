"""Allowlisted Plotly charts built from analytical rows, with no model-supplied code."""
from dataclasses import dataclass
from html import escape
import re

import plotly.graph_objects as go

from .agent import label
from .analytics import DELAY_BINS
from .insights import DIMENSIONS, TIME, number_value, tr


CHARTS = {
    "auto": ("Automatic", "تلقائي"), "bar": ("Bar", "أعمدة"), "horizontal": ("Horizontal bar", "أشرطة أفقية"),
    "grouped": ("Grouped bar", "أعمدة مجمعة"), "stacked": ("Stacked bar", "أعمدة مكدسة"),
    "line": ("Line", "خطي"), "pie": ("Pie", "دائري"), "donut": ("Donut", "حلقي"),
    "scatter": ("Scatter", "مبعثر"), "histogram": ("Histogram", "مدرج تكراري"),
    "box": ("Box plot", "مخطط صندوقي"), "heatmap": ("Heatmap", "خريطة حرارية"),
    "map": ("Airport map", "خريطة المطارات"), "none": ("Table only", "الجدول فقط"),
}
REQUESTS = {
    "horizontal": r"horizontal (?:bar|chart)|أشرطة أفقية",
    "grouped": r"grouped (?:bar|chart)|أعمدة مجمعة",
    "stacked": r"stacked (?:bar|chart)|أعمدة مكدسة",
    "heatmap": r"heat\s?map|خريطة حرارية",
    "histogram": r"histogram|مدرج تكراري",
    "box": r"box\s?plot|مخطط صندوقي",
    "scatter": r"scatter(?:\s+plot)?|مخطط مبعثر",
    "donut": r"doughnut|donut|مخطط حلقي",
    "pie": r"pie chart|مخطط دائري",
    "line": r"line (?:chart|graph|plot)|مخطط خطي",
    "bar": r"bar (?:chart|graph|plot)|مخطط أعمدة",
    "map": r"map|خريطة",
}
BINS = set(DELAY_BINS)
ADDITIVE = {
    "flights", "completed", "arrival_eligible", "departure_eligible", "on_time_arrivals", "on_time_departures",
    "delayed_arrivals", "delayed_departures", "cancelled", "diverted", "reported_minutes",
    "arrival_60_plus", "arrival_120_plus", "early_arrivals",
}
PARTITION = {"flights", "completed", "cancelled", "reported_minutes", "reason_share_pct", "reported_share_pct"}
SHARES = {"reason_share_pct", "reported_share_pct"}


class InvalidChart(ValueError):
    pass


@dataclass(frozen=True)
class ChartSpec:
    kind: str
    dimensions: tuple
    metrics: tuple


def chart_request(question):
    return next((kind for kind, pattern in REQUESTS.items()
                 if re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", question, re.I)), "auto")


def columns(result):
    return (tuple(name for name in result.columns if name in DIMENSIONS),
            tuple(name for name in result.columns if name not in DIMENSIONS
                  and any(number_value(row[result.columns.index(name)]) is not None for row in result.rows)))


def chart_spec(result, requested, selected=()):
    if requested not in CHARTS:
        raise InvalidChart("Unknown chart type.")
    dimensions, metrics = columns(result)
    if selected:
        if any(metric not in metrics for metric in selected) or len(set(selected)) != len(selected):
            raise InvalidChart("Choose measured columns from this result.")
        metrics = tuple(selected)
    if requested == "none" or not metrics or not result.rows:
        return None
    if requested == "auto":
        if not dimensions or len(result.rows) < 2:
            return None
        if dimensions[0] in BINS:
            requested = "histogram"
        elif len(dimensions) == 2:
            requested = "grouped" if dimensions[0] in TIME else "heatmap"
        elif dimensions[0] in TIME:
            requested = "line"
        else:
            requested = "horizontal" if len(result.rows) > 8 or dimensions[0] == "route" else "bar"
    if BINS.intersection(dimensions) and requested not in {"histogram", "bar", "horizontal"}:
        raise InvalidChart("Delay bins contain frequencies. Choose a histogram or bar chart.")
    required = {"bar": (1,), "horizontal": (1,), "line": (1, 2), "grouped": (1, 2), "stacked": (1, 2),
                "pie": (1,), "donut": (1,), "heatmap": (2,), "map": (1,)}
    if requested in required and len(dimensions) not in required[requested]:
        raise InvalidChart("This chart needs a different number of grouping columns.")
    if requested == "line" and dimensions[0] not in TIME:
        raise InvalidChart("Line charts require a chronological grouping.")
    if requested == "scatter" and len(metrics) < 2:
        raise InvalidChart("Scatter requires two measured columns.")
    if requested in {"grouped", "stacked"} and len(dimensions) == 1 and len(metrics) < 2:
        raise InvalidChart("This comparison needs two series.")
    if requested == "stacked" and (not set(metrics) <= ADDITIVE or (len(dimensions) == 1 and len(metrics) > 1)):
        raise InvalidChart("Stacking requires disjoint groups of one additive measure.")
    if requested == "map" and dimensions[0] not in {"origin", "destination"}:
        raise InvalidChart("Maps require an origin or destination airport grouping.")
    if requested in {"pie", "donut"}:
        values = [number_value(row[result.columns.index(metrics[0])]) for row in result.rows]
        if (result.truncated or len(values) < 2 or metrics[0] not in PARTITION
                or any(value is None or value < 0 for value in values) or not sum(values)
                or (metrics[0] in SHARES and abs(sum(values) - 100) > .01)):
            raise InvalidChart("Composition charts require a complete nonnegative partition.")
    multiple = requested in {"grouped", "stacked"} and len(dimensions) == 1
    if multiple:
        # Metrics with different definitions may be compared only when their units agree.
        if len({unit(metric) for metric in metrics}) > 1:
            raise InvalidChart("Choose measures with compatible units for grouped bars.")
        metrics = metrics[:4]
    else:
        metrics = metrics[:2] if requested == "scatter" else metrics[:1]
    return ChartSpec(requested, dimensions, metrics)


def unit(metric):
    if metric.endswith("_pct"):
        return "%"
    if metric.endswith("_pp"):
        return "pp"
    if "_minutes" in metric or metric in BINS:
        return "min"
    if metric.endswith("_miles"):
        return "mi"
    return "count"


def axis_label(name, language):
    title = label(name, language)
    units = unit(name)
    if name.endswith("_bin") and language == "en":
        return title + " start (min)"
    return f"{title} ({units})" if units != "count" and "(" not in title else title


def category(value, language):
    return escape(str(value)) if value is not None else tr(language, "Unknown", "غير معروف")


def figure_for(result, spec, language="en", dark=False, coordinates=None):
    dimension_indices = [result.columns.index(name) for name in spec.dimensions]
    metric_indices = [result.columns.index(name) for name in spec.metrics]
    rows = [(tuple(row[i] for i in dimension_indices), tuple(number_value(row[i]) for i in metric_indices))
            for row in result.rows]
    kind = spec.kind
    first_metric = spec.metrics[0]
    title = axis_label(first_metric, language)
    x_title = label(spec.dimensions[0], language) if spec.dimensions else ""
    y_title = title
    value_label = tr(language, "Groups", "المجموعات")
    color = "#25BCE8" if dark else "#2563EB"
    figure = go.Figure()
    measure = [values[0] for _, values in rows]
    if kind in {"pie", "donut"}:
        figure.add_pie(labels=[category(keys[0], language) for keys, _ in rows], values=measure,
                       hole=.46 if kind == "donut" else 0, sort=False,
                       hovertemplate="%{label}<br>%{value:,.2f}<br>%{percent}<extra></extra>")
    elif kind == "scatter":
        y_title = axis_label(spec.metrics[1], language)
        title, x_title = f"{y_title} / {title}", title
        figure.add_scatter(x=measure, y=[value[1] for _, value in rows], mode="markers",
                           text=[" · ".join(category(key, language) for key in keys) for keys, _ in rows],
                           hovertemplate="%{text}<br>%{x:,.2f} / %{y:,.2f}<extra></extra>",
                           marker={"size": 9, "color": color})
    elif kind in {"histogram", "box"}:
        title = f"{CHARTS[kind][language == 'ar']} · {title}"
        if kind == "histogram" and spec.dimensions and spec.dimensions[0] in BINS:
            x_title = axis_label(spec.dimensions[0], language)
            figure.add_bar(x=[keys[0] + 7.5 for keys, _ in rows], y=measure, width=15,
                           text=[f"{keys[0]} ≤ x < {keys[0] + 15}" for keys, _ in rows],
                           marker_color=color, hovertemplate="%{text}<br>%{y:,.0f}<extra></extra>")
        elif kind == "histogram":
            x_title, y_title = axis_label(first_metric, language), value_label
            figure.add_histogram(x=measure, marker_color=color, hovertemplate="%{x}<br>%{y}<extra></extra>")
        else:
            x_title = ""
            figure.add_box(y=measure, name=axis_label(first_metric, language), marker_color=color, boxpoints="outliers")
    elif kind == "heatmap":
        x_values = list(dict.fromkeys(keys[0] for keys, _ in rows))
        y_values = list(dict.fromkeys(keys[1] for keys, _ in rows))
        grid = {keys: values[0] for keys, values in rows}
        y_title = label(spec.dimensions[1], language)
        figure.add_heatmap(x=[category(x, language) for x in x_values],
                           y=[category(y, language) for y in y_values],
                           z=[[grid.get((x, y)) for x in x_values] for y in y_values],
                           colorscale="Blues", hoverongaps=False, colorbar={"title": unit(first_metric)},
                           hovertemplate="%{y} · %{x}<br>%{z:,.2f}<extra></extra>")
    elif kind == "map":
        plotted = [(keys[0], values[0], coordinates[keys[0]]) for keys, values in rows
                   if coordinates and keys[0] in coordinates and values[0] is not None]
        if not plotted:
            raise InvalidChart("No valid coordinates are available for the returned airports.")
        figure.add_scattergeo(
            lat=[position[0] for _, _, position in plotted], lon=[position[1] for _, _, position in plotted],
            text=[category(code, language) for code, _, _ in plotted], customdata=[v for _, v, _ in plotted],
            mode="markers", marker={"size": 11, "color": [v for _, v, _ in plotted], "colorscale": "Blues",
                                   "showscale": True, "colorbar": {"title": unit(first_metric)}},
            hovertemplate="%{text}<br>%{customdata:,.2f}<extra></extra>",
        )
        figure.update_geos(scope="usa", showland=True, landcolor="#CBD5E1", bgcolor="#0C263D" if dark else "#F4FAFF")
        title += " · " + tr(language, f"{len(plotted)} of {len(rows)} rows mapped", f"تم عرض {len(plotted)} من {len(rows)} صفوف")
    else:
        series = list(dict.fromkeys(keys[1] for keys, _ in rows)) if len(spec.dimensions) == 2 else [None]
        for group in series:
            subset = [(keys[0], values) for keys, values in rows
                      if len(keys) == 1 or keys[1] == group]
            if kind == "line":
                # Keep missing months as gaps and avoid connecting over a missing result row.
                values = dict(subset)
                periods = range(min(values), max(values) + 1)
                figure.add_scatter(x=list(periods), y=[values.get(period, (None,))[0] for period in periods],
                                   name=category(group, language) if group is not None else title,
                                   mode="lines+markers", connectgaps=False)
                continue
            for index, metric in enumerate(spec.metrics):
                categories = [category(key, language) for key, _ in subset]
                numeric = [values[index] for _, values in subset]
                name = category(group, language) if len(spec.dimensions) == 2 else axis_label(metric, language)
                if kind == "horizontal":
                    figure.add_bar(x=numeric, y=categories, orientation="h", name=name, marker_color=color)
                    figure.update_yaxes(autorange="reversed", type="category")
                    x_title, y_title = title, x_title
                else:
                    figure.add_bar(x=categories, y=numeric, name=name)
                    figure.update_xaxes(type="category")
        figure.update_layout(barmode="stack" if kind == "stacked" else "group")
        if len(spec.metrics) > 1:
            title = tr(language, "Measure comparison", "مقارنة المقاييس")
            y_title = unit(first_metric)
    background = "#06182A" if dark else "#F4FAFF"
    figure.update_layout(template="plotly_dark" if dark else "plotly_white", title={"text": title, "x": .01},
                         xaxis_title=x_title, yaxis_title=y_title, margin={"l": 65, "r": 32, "t": 70, "b": 56},
                         paper_bgcolor=background, plot_bgcolor=background, height=460,
                         showlegend=len(figure.data) > 1 or kind in {"pie", "donut"})
    return figure
