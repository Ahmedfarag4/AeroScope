"""Predictive workspace and model-backed chat presentation."""
from datetime import date, time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ..insights import tr
from .features import InvalidScenario, Scenario
from .inference import ModelUnavailable, evaluation, predictor


TASKS = {
    "delay": ("Arrival ≥15 min late", "الوصول متأخراً 15 دقيقة فأكثر"),
    "cancellation": ("Cancellation", "الإلغاء"),
    "duration": ("Estimated arrival delay", "تقدير تأخر الوصول"),
}
FEATURES = {
    "airline": ("Airline", "شركة الطيران"), "origin": ("Origin", "المغادرة"),
    "destination": ("Destination", "الوصول"), "route": ("Directional route", "المسار الاتجاهي"),
    "time_band": ("Scheduled departure band", "فترة المغادرة المجدولة"),
    "day_of_week": ("Day of week", "يوم الأسبوع"), "month_sin": ("Month (sine)", "الشهر (جيب)"),
    "month_cos": ("Month (cosine)", "الشهر (جيب تمام)"), "distance": ("Distance", "المسافة"),
}
RISKS = {
    "low": ("Below review threshold", "أقل من حد المراجعة"),
    "elevated": ("Review", "للمراجعة"), "high": ("High relative risk", "مخاطرة نسبية مرتفعة"),
}


def named(table, key, language):
    return table[key][int(language == "ar")]


def experimental_notice(language):
    st.warning(tr(language, "Experimental 2015 models for historical exploration only. "
                  "Do not use these estimates for live flights or operational decisions.",
                  "نماذج تجريبية للاستكشاف التاريخي لعام 2015 فقط. "
                  "تجنّب استخدام هذه التقديرات للرحلات الحالية أو القرارات التشغيلية."))


def estimates(rows, language):
    for row in rows:
        schedule, tasks = row["schedule"], row["tasks"]
        st.markdown(f"**{schedule['airline']} · {schedule['origin']} → {schedule['destination']} · "
                    f"{schedule['flight_date']} · {schedule['departure_time']}**")
        for cell, (task, value) in zip(st.columns(3), tasks.items(), strict=True):
            title = named(TASKS, task, language)
            if task == "duration":
                cell.metric(title, f"{value['value']:.1f} " + tr(language, "min", "دقيقة"))
                low, high = value["interval"]
                cell.caption(tr(language, f"Nominal 90% range: {low:.0f} to {high:.0f} min",
                                f"نطاق اسمي 90%: من {low:.0f} إلى {high:.0f} دقيقة"))
                cell.caption(tr(language, f"Observed holdout coverage: {value['coverage']:.1%}",
                                f"التغطية الفعلية في الاختبار: {value['coverage']:.1%}"))
            else:
                cell.metric(title, f"{value['value']:.1%}")
                cell.caption(named(RISKS, value["risk"], language))
                if task == "cancellation" and (precision := value.get("holdout_review_precision")) is not None:
                    cell.caption(tr(language, f"Holdout review precision: {precision:.1%}",
                                    f"دقة تنبيهات المراجعة في الاختبار: {precision:.1%}"))
        st.caption(tr(language, "Delay probability and signed duration apply to eligible completed flights. "
                      "Cancellation probability applies to scheduled flights. Negative minutes indicate early arrival.",
                      "احتمال التأخر ومدته الموقعة للرحلات المكتملة المؤهلة. احتمال الإلغاء للرحلات المجدولة. "
                      "الدقائق السالبة تعني الوصول المبكر."))
        st.caption(tr(language, "Review labels are relative to historical thresholds. Coverage summarizes held-out flights and can vary by scenario.",
                      "تصنيفات المراجعة مرتبطة بحدود تاريخية. التغطية ملخص لرحلات الاختبار وقد تختلف حسب السيناريو."))
        if row["unseen"]:
            st.caption(tr(language, "Rare or unavailable categories: ", "فئات نادرة أو غير متاحة: ")
                       + ", ".join(named(FEATURES, name, language) for name in row["unseen"]))
        distance = schedule["distance"]
        st.caption(tr(language, f"Distance used: {distance:,} mi.", f"المسافة المستخدمة: {distance:,} ميل.") if distance
                   else tr(language, "Distance unavailable.", "المسافة غير متاحة."))
        with st.expander(tr(language, "Why these estimates?", "ما العوامل وراء هذه التقديرات؟")):
            st.caption(tr(language, "TreeSHAP describes model behavior. Contributions are in calibrated log-odds "
                          "for probabilities and in minutes for duration. Related features can share attribution.",
                          "تصف TreeSHAP سلوك النموذج. مساهمات الاحتمال في لوغاريتم الأرجحية المعاير "
                          "ومساهمات المدة بالدقائق. قد تتشارك السمات المرتبطة في المساهمة."))
            for task, value in tasks.items():
                st.markdown(f"**{named(TASKS, task, language)}**")
                st.text(" · ".join(f"{named(FEATURES, name, language)} {effect:+.3f}" for name, effect in value["factors"]))
                if task == "duration":
                    st.caption(tr(language, "Observed holdout interval coverage ", "تغطية الاختبار ")
                               + f"{value['coverage']:.1%}")
                else:
                    limits = value["thresholds"]
                    st.caption(f"{named(RISKS, 'elevated', language)} ≥ {limits['review']:.1%} · "
                               f"{named(RISKS, 'high', language)} ≥ {limits['high']:.1%}")


def show_plot(fig, key):
    fig.update_layout(template="plotly_dark" if st.context.theme.type == "dark" else "plotly_white",
                      margin={"l": 42, "r": 23, "t": 50, "b": 45}, height=330)
    st.plotly_chart(fig, width="stretch", key=key)


def dashboard(records, language, key):
    task = st.selectbox(tr(language, "Prediction task", "مهمة التنبؤ"), list(records),
                        format_func=lambda name: named(TASKS, name, language), key=f"eval_task_{key}")
    record = records[task]
    test = record["test"]
    st.caption(tr(language, "November–December 2015 holdout", "اختبار نوفمبر وديسمبر 2015")
               + f" · {test['rows']:,} · {record['selected']}")
    metrics = (("MAE", "mae"), ("RMSE", "rmse"), ("R²", "r2")) if task == "duration" else (
        ("PR average precision", "average_precision"), ("ROC AUC", "roc_auc"), ("Brier", "brier"),
    )
    for cell, (label, metric) in zip(st.columns(3), metrics, strict=True):
        cell.metric(label, f"{test[metric]:.3f}")
    if task == "duration":
        st.caption(tr(language, f"Nominal interval 90% · observed coverage {test['empirical_90pct_coverage']:.1%}",
                      f"النطاق الاسمي 90% · التغطية الفعلية {test['empirical_90pct_coverage']:.1%}"))
        st.caption(tr(language, "Residuals P05 / P50 / P95 (minutes)", "البواقي عند المئينات 5 و50 و95 (دقائق)")
                   + " · " + " / ".join(f"{value:.1f}" for value in test["residual_quantiles"]))
        with st.expander(tr(language, "Errors by airline and airport", "الأخطاء حسب شركة الطيران والمطار")):
            group = st.selectbox(tr(language, "Group", "المجموعة"), list(test["by_group"]),
                                 format_func=lambda name: named(FEATURES, name, language), key=f"errors_{key}")
            st.dataframe(pd.DataFrame(test["by_group"][group]), hide_index=True, width="stretch")
    else:
        st.caption(tr(language, "Observed event rate", "معدل الحدث الفعلي") + f" {test['prevalence']:.2%} · "
                   + f"Accuracy {test['accuracy']:.3f} · Precision {test['precision']:.3f} · "
                   + f"Recall {test['recall']:.3f} · F1 {test['f1']:.3f}")
        labels = [tr(language, "Negative", "سلبي"), tr(language, "Positive", "إيجابي")]
        confusion = go.Figure(go.Heatmap(x=labels, y=labels, z=test["confusion"], colorscale="Blues", texttemplate="%{z:,}"))
        confusion.update_layout(title=tr(language, "Confusion matrix", "مصفوفة الالتباس"),
                                xaxis_title=tr(language, "Predicted", "المتوقع"), yaxis_title=tr(language, "Observed", "الفعلي"))
        confusion.update_yaxes(autorange="reversed")
        show_plot(confusion, f"confusion_{key}")
        with st.expander(tr(language, "Probability calibration", "معايرة الاحتمالات")):
            st.caption(tr(language, "Holdout Brier, raw / calibrated", "درجة برير في الاختبار قبل المعايرة وبعدها")
                       + f" · {test['uncalibrated_brier']:.6f} / {test['brier']:.6f}")
            points = test["calibration"]
            reliability = go.Figure(go.Scatter(x=[row["predicted"] for row in points],
                                               y=[row["observed"] for row in points], mode="markers+lines"))
            reliability.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line={"dash": "dot"}))
            reliability.update_layout(xaxis_title=tr(language, "Mean prediction", "متوسط التوقع"),
                                      yaxis_title=tr(language, "Observed frequency", "التكرار المرصود"), showlegend=False)
            show_plot(reliability, f"calibration_{key}")
    st.markdown(tr(language, "**September model comparison**", "**مقارنة النماذج في سبتمبر**"))
    st.dataframe(pd.DataFrame(record["candidates"]), hide_index=True, width="stretch")
    primary = "mae" if task == "duration" else "average_precision"
    st.caption(tr(language, "Holdout model / dummy baseline", "النموذج المختار / خط الأساس في الاختبار")
               + f" · {primary}: {test[primary]:.4f} / {test['baseline'][primary]:.4f}")
    ordered = sorted(record["gain"].items(), key=lambda item: item[1])
    total = sum(record["gain"].values())
    if total:
        importance = go.Figure(go.Bar(x=[100 * value / total for _, value in ordered],
                                      y=[named(FEATURES, name, language) for name, _ in ordered],
                                      orientation="h", marker_color="#25BCE8"))
        importance.update_layout(title=tr(language, "Global tree split gain", "أهمية السمات في تقسيم الشجرة"),
                                 xaxis_title=tr(language, "Share of total gain (%)", "حصة الأهمية الكلية (%)"))
        show_plot(importance, f"gain_{key}")


def render_prediction(payload, language, key):
    experimental_notice(language)
    if payload["kind"] == "evaluation":
        dashboard(payload["tasks"], language, key)
    else:
        estimates(payload["rows"], language)


def workspace():
    language = st.selectbox("Language · اللغة", ["en", "ar"], format_func={"en": "English", "ar": "العربية"}.get)
    st.header(tr(language, "Predictive Intelligence", "الذكاء التنبؤي"))
    experimental_notice(language)
    st.caption(tr(language, "Historical 2015 schedule scenarios. Models were trained on January–August "
                  "and evaluated on November–December.",
                  "سيناريوهات الجداول التاريخية لعام 2015. دُرّبت النماذج من يناير إلى أغسطس وقُيّمت في نوفمبر وديسمبر."))
    try:
        engine = predictor()
    except ModelUnavailable:
        st.warning(tr(language, "The model bundle is unavailable. Run local dataset preparation and training.",
                      "حزمة النماذج غير متاحة. نفّذ إعداد البيانات والتدريب المحلي."))
        return
    sections = {
        "scenario": tr(language, "Flight scenario", "سيناريو الرحلة"),
        "evaluation": tr(language, "Model evaluation", "تقييم النماذج"),
    }
    section = st.radio(tr(language, "Predictive view", "عرض التنبؤ"), list(sections), horizontal=True,
                       format_func=sections.get, key="predictive_view", label_visibility="collapsed")
    if section == "scenario":
        categories = engine.schema["categories"]
        with st.form("historical_flight"):
            codes = {}
            for cell, (field, preferred) in zip(st.columns(3), (("airline", "AA"), ("origin", "ATL"), ("destination", "LAX"))):
                options = categories[field]
                codes[field] = cell.selectbox(named(FEATURES, field, language), options,
                                              index=options.index(preferred) if preferred in options else 0)
            left, right = st.columns(2)
            day = left.date_input(tr(language, "Scheduled local date", "التاريخ المحلي المجدول"),
                                   value=date(2015, 11, 12), min_value=date(2015, 1, 1), max_value=date(2015, 12, 31))
            departure = right.time_input(tr(language, "Scheduled local departure", "المغادرة المحلية المجدولة"), value=time(8, 30))
            submitted = st.form_submit_button(tr(language, "Estimate historical risk", "احسب المخاطر التاريخية"), type="primary")
        if submitted:
            try:
                scenario = Scenario.parse({**codes, "flight_date": day.isoformat(), "departure_time": departure.strftime("%H:%M")})
                st.session_state["historical_estimate"] = engine.score([scenario])
            except (InvalidScenario, ModelUnavailable):
                st.session_state.pop("historical_estimate", None)
                st.error(tr(language, "Use different origin and destination airports and a valid 2015 schedule.",
                            "اختر مطاري مغادرة ووصول مختلفين وجدولاً صالحاً لعام 2015."))
        if existing := st.session_state.get("historical_estimate"):
            estimates(existing, language)
    else:
        dashboard(evaluation(engine.manifest), language, "workspace")
