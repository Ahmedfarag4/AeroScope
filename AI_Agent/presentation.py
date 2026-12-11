"""Phase 2 rendering and export controls for verified Streamlit chat responses."""
import logging
from time import perf_counter

import pandas as pd
import streamlit as st

from .agent import label
from .charts import CHARTS, InvalidChart, axis_label, chart_request, chart_spec, columns, figure_for
from .config import ConfigurationError, event
from .database import Database, DatabaseError
from .exports import chart_png, csv_bytes, excel_bytes, pdf_bytes
from .insights import (
    correlation, findings, formatted, group_name, month_over_month, monthly_changes, proportion_intervals,
    recommendation, summarize, tr,
)


METHODS = {"iqr": "IQR · 1.5 × IQR", "mad": "MAD · 3.5 × 1.4826 × MAD", "z": "Z-score · 3 × SD"}


def analytics_metrics(result, metric, method, language):
    summary = summarize(result, metric, method)
    labels = (
        tr(language, "Measured groups", "المجموعات المقاسة"), tr(language, "Missing", "المفقودة"),
        tr(language, "Mean", "المتوسط"), tr(language, "Median", "الوسيط"),
        tr(language, "Sample standard deviation", "الانحراف المعياري للعينة"),
        tr(language, "10th percentile", "المئين 10"), tr(language, "90th percentile", "المئين 90"),
    )
    values = (summary.count, summary.missing, summary.mean, summary.median, summary.stdev, summary.p10, summary.p90)
    st.dataframe(pd.DataFrame({
        tr(language, "Statistic", "الإحصاء"): labels,
        tr(language, "Value", "القيمة"): [formatted(value) for value in values],
    }), hide_index=True, width="stretch")
    return summary


def anomaly_text(flag, language):
    method = METHODS[flag.method]
    group, value, baseline = group_name(flag.group), formatted(flag.value), formatted(flag.baseline)
    lower, upper = formatted(flag.lower), formatted(flag.upper)
    return tr(language, f"{method} · {group} measured {value} against baseline {baseline} "
              f"and thresholds {lower} to {upper}.",
              f"{method} · القيمة في {group} بلغت {value} مقابل خط الأساس {baseline} والحدود {lower} إلى {upper}.")


def map_coordinates(result, dimension):
    index = result.columns.index(dimension)
    codes = tuple(dict.fromkeys(row[index] for row in result.rows))
    cache = st.session_state.setdefault("airport_maps", {})
    if codes not in cache:
        if len(cache) >= 16:
            cache.pop(next(iter(cache)))
        cache[codes] = Database().airport_coordinates(codes)
    return cache[codes]


def render_exports(question, answer, index, figure, summary, extra_findings, methods, context):
    language, result = answer.language, answer.result
    with st.expander(tr(language, "Downloads", "التنزيلات")):
        # CSV/XLSX and PDF all export the exact bounded SQL result. The chart is the selected view of it.
        left, right = st.columns(2)
        left.download_button("CSV", csv_bytes(result, language), "aeroscope-results.csv", "text/csv",
                             key=f"csv_{index}", on_click="ignore")
        right.download_button("Excel", excel_bytes(result, language), "aeroscope-results.xlsx",
                              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              key=f"xlsx_{index}", on_click="ignore")
        if st.button(tr(language, "Prepare report and chart", "إعداد التقرير والمخطط") if figure
                     else tr(language, "Prepare PDF report", "إعداد تقرير PDF"), key=f"prepare_{index}"):
            with st.spinner(tr(language, "Preparing downloads…", "جارٍ إعداد التنزيلات…")):
                png = None
                if figure:
                    try:
                        png = chart_png(figure)
                    except Exception as exc:
                        event(logging.WARNING, "chart_export_unavailable", error_type=type(exc).__name__)
                        st.warning(tr(language, "The chart image could not be exported. Check the local browser setup.",
                                      "تعذر تصدير صورة المخطط. تحقق من إعداد المتصفح المحلي."))
                try:
                    notes = methods + ([tr(language, "The selected chart could not be exported.",
                                           "تعذر تصدير المخطط المحدد.")] if figure and not png else [])
                    other_metrics = [name for name in columns(result)[1] if name != summary.metric][:2]
                    summaries = [summary, *(summarize(result, name, "iqr") for name in other_metrics)]
                    pdf = pdf_bytes(result, language, question, summaries, png, extra_findings, notes)
                    st.session_state["report_download"] = (index, context, pdf, png)
                except Exception as exc:
                    event(logging.WARNING, "report_export_unavailable", error_type=type(exc).__name__)
                    st.error(tr(language, "The PDF could not be prepared. Check the report font and dependencies.",
                                "تعذر إعداد ملف PDF. تحقق من خط التقرير والتبعيات."))
        generated = st.session_state.get("report_download")
        if generated and generated[:2] == (index, context):
            _, _, pdf, png = generated
            st.download_button(tr(language, "Download PDF", "تنزيل PDF"), pdf, "aeroscope-report.pdf",
                               "application/pdf", key=f"pdf_{index}", on_click="ignore")
            if png:
                st.download_button(tr(language, "Download chart PNG", "تنزيل صورة المخطط"), png, "aeroscope-chart.png",
                                   "image/png", key=f"png_{index}", on_click="ignore")


def queue_followup(question):
    st.session_state["followup_question"] = question


def render_analysis(question, answer, index):
    result, language = answer.result, answer.language
    dimensions, metrics = columns(result)
    if not metrics:
        return
    if result.truncated:
        st.warning(tr(language, "The result is truncated. Charts, findings and exports cover the returned rows only.",
                      "النتيجة مقتطعة. تغطي المخططات والاستنتاجات والتنزيلات الصفوف المعروضة فقط."))
    if len(result.rows) == 1 and not dimensions:
        for cell, metric in zip(st.columns(min(3, len(metrics))), metrics[:3]):
            cell.metric(axis_label(metric, language), formatted(result.rows[0][result.columns.index(metric)]))
        summary = summarize(result, metrics[0])
        render_exports(question, answer, index, None, summary, [], [], ("single",))
        return
    default_chart = chart_request(question)
    theme = st.context.theme.type == "dark"
    kind = "none"
    chosen = ()
    if len(result.rows) > 1:
        with st.expander(tr(language, "Chart settings", "إعدادات المخطط")):
            kinds = list(CHARTS)
            kind = st.selectbox(tr(language, "Chart type", "نوع المخطط"), kinds, index=kinds.index(default_chart),
                                format_func=lambda option: CHARTS[option][language == "ar"], key=f"chart_kind_{index}")
            chosen = st.multiselect(tr(language, "Chart measures", "مقاييس المخطط"), metrics,
                                    format_func=lambda metric: axis_label(metric, language), key=f"chart_metrics_{index}",
                                    max_selections=4)
    figure = None
    try:
        spec = chart_spec(result, kind, chosen)
        if spec:
            coordinates = map_coordinates(result, spec.dimensions[0]) if spec.kind == "map" else None
            start = perf_counter()
            figure = figure_for(result, spec, language, theme, coordinates)
            event(logging.INFO, "chart_render", duration_ms=round((perf_counter() - start) * 1000, 2), chart=spec.kind)
    except InvalidChart as error:
        st.info(tr(language, str(error), "نوع المخطط غير مناسب للأعمدة أو الصفوف المعروضة. اختر نوعاً أو مقياساً آخر."))
    except (DatabaseError, ConfigurationError):
        st.info(tr(language, "The airport coordinates could not be loaded.", "تعذر تحميل إحداثيات المطارات."))
    if figure:
        st.plotly_chart(figure, width="stretch", key=f"plot_{index}",
                        config={"displaylogo": False, "modeBarButtonsToRemove": ["toImage"], "scrollZoom": False})
        if kind in {"histogram", "box"} and not any(name.endswith("_bin") for name in dimensions):
            st.caption(tr(language, "Distribution across returned groups.", "توزيع القيم عبر المجموعات المعروضة."))

    start = perf_counter()
    extra_findings = []
    with st.expander(tr(language, "Statistics and anomalies", "الإحصاءات والقيم الشاذة")):
        metric = st.selectbox(tr(language, "Analyze measure", "اختر المقياس"), metrics,
                              format_func=lambda value: axis_label(value, language), key=f"analysis_metric_{index}")
        method = "mad" if "mad" in question.lower().split() else "z" if "z-score" in question.lower() else "iqr"
        method = st.selectbox(tr(language, "Anomaly method", "طريقة كشف الشذوذ"), list(METHODS),
                              index=list(METHODS).index(method), format_func=METHODS.get, key=f"method_{index}")
        summary = analytics_metrics(result, metric, method, language)
        methods = [tr(language, "Percentiles use linear interpolation. Statistics treat each returned group equally. "
                      "IQR and MAD require at least eight measured groups with nonzero spread. The Z-score also requires "
                      "20 groups and roughly symmetric values.",
                      "تستخدم المئينات الاستيفاء الخطي. تتساوى أوزان المجموعات المعروضة. تتطلب طريقتا IQR وMAD "
                      "ثماني مجموعات على الأقل وتشتتاً غير صفري. تتطلب طريقة Z عشرين مجموعة وقِيماً متماثلة تقريباً.")]
        st.caption(methods[0])
        for flag in summary.anomalies:
            st.text(anomaly_text(flag, language))
        for flag in monthly_changes(result, metric, method):
            line = tr(language, "Consecutive monthly change · ", "تغير شهري متتالٍ · ") + anomaly_text(flag, language)
            st.text(line)
            extra_findings.append(line)
        changes = month_over_month(result, metric)
        if changes:
            st.caption(tr(language, "Adjacent month changes", "التغير بين الأشهر المتتالية"))
            difference = tr(language, "Change (pp)", "التغير (نقطة مئوية)") if metric.endswith("_pct") else tr(
                language, "Change", "التغير"
            )
            st.dataframe(pd.DataFrame(changes, columns=(
                label("month", language), tr(language, "Previous", "السابق"), tr(language, "Current", "الحالي"),
                difference, tr(language, "Relative change (%)", "التغير النسبي (%)"),
            )), hide_index=True, width="stretch")
        if not summary.anomalies and not extra_findings:
            st.caption(tr(language, "No statistical flags under the selected rule and sample requirements.",
                          "لا توجد تنبيهات وفق القاعدة ومتطلبات حجم العينة."))
        comparison = proportion_intervals(result, metric)
        if comparison:
            low, high, separated = comparison
            intervals = " · ".join(f"{group_name(group)} {rate:.2f}% [{lower:.2f}%, {upper:.2f}%]"
                                   for group, rate, lower, upper in (low, high))
            lead = tr(language, "95% Wilson intervals", "فترات ويلسون بنسبة 95%")
            relationship = tr(language, "Separated intervals", "فترات منفصلة") if separated else tr(
                language, "Overlapping intervals", "فترات متداخلة"
            )
            line = f"{lead} · {intervals} · {relationship}"
            st.text(line)
            extra_findings.append(line)
            assumption = tr(language, "Wilson intervals use a binomial independence assumption. Flight outcomes "
                            "can cluster, so nonoverlap is an exploratory screen.",
                            "تفترض فترات ويلسون استقلال النتائج في نموذج ثنائي الحدين. قد تتجمع نتائج الرحلات، "
                            "لذا فإن عدم التداخل مؤشر استكشافي.")
            methods.append(assumption)
            st.caption(assumption)
        if len(metrics) > 1:
            alternatives = [name for name in metrics if name != metric]
            other = st.selectbox(tr(language, "Correlation with", "الارتباط مع"), [None, *alternatives],
                                 index=1 if "correl" in question.lower() or "ارتباط" in question or kind == "scatter" else 0,
                                 format_func=lambda name: axis_label(name, language) if name else tr(language, "None", "بلا"),
                                 key=f"correlation_{index}")
            if other:
                paired = correlation(result, metric, other)
                if paired:
                    r, n, missing = paired
                    line = tr(language, f"{axis_label(metric, language)} / {axis_label(other, language)} · "
                              f"Pearson r={r:.3f} across {n} paired groups, {missing} excluded. Correlation is descriptive.",
                              f"{axis_label(metric, language)} / {axis_label(other, language)} · معامل بيرسون {r:.3f} "
                              f"عبر {n} مجموعات، استُبعدت {missing}. الارتباط وصفي.")
                    st.text(line)
                    extra_findings.append(line)
                else:
                    st.caption(tr(language, "Pearson correlation needs at least three complete, varying pairs in a complete result.",
                                  "يتطلب ارتباط بيرسون ثلاثة أزواج كاملة ومتغيرة على الأقل في نتيجة كاملة."))
    event(logging.INFO, "descriptive_analysis", duration_ms=round((perf_counter() - start) * 1000, 2),
          rows=len(result.rows))

    st.markdown(tr(language, "**Key findings**", "**أبرز النتائج**"))
    for line in findings(summary, language):
        st.text(line)
    if summary.anomalies or extra_findings:
        st.caption(tr(language, "Statistical flags and associations are leads for historical review. Causal explanations require supporting evidence.",
                      "التنبيهات والارتباطات مؤشرات للمراجعة التاريخية. تتطلب التفسيرات السببية أدلة داعمة."))
    with st.expander(tr(language, "Historical decision support", "دعم القرار التاريخي")):
        st.text(recommendation(summary, language))
        st.caption(tr(language, "Use comparable denominators and the 2015 context when reviewing differences.",
                      "استخدم مقامات قابلة للمقارنة وسياق عام 2015 عند مراجعة الفروق."))
    context = (kind, tuple(chosen), metric, method, tuple(extra_findings), theme)
    render_exports(question, answer, index, figure, summary, extra_findings, methods, context)
    if index == len(st.session_state.history) - 1 and dimensions:
        followup = tr(language, "Show monthly flight volume and arrival delay rates for the same scope.",
                      "اعرض عدد الرحلات ونسبة تأخر الوصول شهرياً لنفس النطاق.")
        st.button(tr(language, "Follow up with monthly trends", "متابعة الاتجاهات الشهرية"),
                  key=f"followup_{index}", on_click=queue_followup, args=(followup,))
