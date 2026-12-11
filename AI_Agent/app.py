from decimal import Decimal
import logging

import pandas as pd
import streamlit as st

from AI_Agent.agent import ARABIC, Agent, Answer, label
from AI_Agent.config import ConfigurationError, load_settings
from AI_Agent.database import Database
from AI_Agent.ml.view import render_prediction, workspace
from AI_Agent.provider import ChatProvider
from AI_Agent.presentation import render_analysis

st.set_page_config(page_title="AeroScope AI | Aviation Intelligence Agent",
                   page_icon="✈", layout="centered")
logging.basicConfig(level=logging.INFO, format="%(message)s")
load_settings()

SUGGESTIONS = {
    "Executive performance": "How many flights were there and what were the arrival delay and cancellation rates?",
    "Airline comparisons": "Compare American Airlines and Delta by on-time arrival rate.",
    "Busiest routes": "Which 5 directional routes had the most flights?",
    "اتجاهات التأخير": "ما نسبة تأخر الوصول لكل شهر في عام 2015؟",
}
st.session_state.setdefault("history", [])

with st.sidebar:
    st.subheader("AeroScope AI")
    st.caption("2015 US domestic flights")
    page = st.radio("Workspace · مساحة العمل", ["Historical analytics", "Predictive Intelligence"])
    st.markdown("Choose **Light** or **Dark** from the app menu.")
    if st.button("New conversation", width="stretch"):
        st.session_state.history = []
        st.session_state.pop("report_download", None)
        st.rerun()

st.html("""
<style>
  [data-testid="stMainBlockContainer"] {max-width: 57rem; padding-top: 4.75rem;}
  [data-testid="stText"] {white-space: pre-wrap; overflow-wrap: anywhere;}
  .flight-banner {
    padding: clamp(1.2rem, 4vw, 2rem);
    border: 1px solid #477f9d;
    border-radius: 1.2rem;
    background: radial-gradient(ellipse at right top, #155075, #0c263d 55%, #06182a);
    color: #f4faff;
    margin-bottom: 1.4rem;
  }
  .flight-banner h1 {margin: 0; padding: .14em 0; color: #f4faff; font-size: clamp(1.65rem, 5vw, 2.8rem);}
  .flight-banner p {margin: 0; color: #c5d8e9;}
  .flight-banner .mark {color: #25bce8; font-weight: 750; letter-spacing: .04em;}
</style>
<section class="flight-banner">
  <div class="mark">✈ AeroScope AI</div>
  <h1>Aviation Intelligence Agent</h1>
  <p>Explore 2015 US domestic flights in English or Arabic.</p>
</section>
""")

if page == "Predictive Intelligence":
    workspace()
    st.stop()

def render_turn(index, question, answer):
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant", avatar="✈"):
        if answer.status in {"invalid", "error"}:
            st.warning(answer.text)
        else:
            st.text(answer.text)
        if answer.prediction:
            render_prediction(answer.prediction, answer.language, f"chat_{index}")
        if answer.status == "ok" and answer.result and answer.result.rows:
            render_analysis(question, answer, index)
        if answer.result and answer.result.rows:
            frame = pd.DataFrame(
                [[float(item) if isinstance(item, Decimal) else item for item in row]
                 for row in answer.result.rows],
                columns=[label(name, answer.language) for name in answer.result.columns],
            )
            st.dataframe(frame, hide_index=True, width="stretch")
            if answer.plan and answer.plan.get("report") == "cancellation_reasons":
                st.caption("A شركة الطيران · B الطقس · C نظام الملاحة الجوية · D الأمن"
                           if answer.language == "ar"
                           else "A Carrier · B Weather · C National Air System · D Security")
        if answer.query:
            with st.expander("Inspect SQL · عرض الاستعلام"):
                st.code(answer.query.sql, language="sql")
                if answer.query.params:
                    st.caption("Parameters in binding order")
                    st.write([str(param) for param in answer.query.params])


suggested = None
if not st.session_state.history:
    st.markdown("**Suggested questions**")
    for i, (title, question) in enumerate(SUGGESTIONS.items()):
        if st.button(title, key=f"question_{i}", width="stretch", help=question):
            suggested = question

for index, (question, answer) in enumerate(st.session_state.history):
    render_turn(index, question, answer)

entered = st.chat_input("Ask about flight performance · اسأل عن أداء الرحلات", max_chars=2000)
followup = st.session_state.pop("followup_question", None)
if question := entered or suggested or followup:
    with st.spinner("Checking flight data…"):
        try:
            answer = Agent(ChatProvider(), Database()).ask(question, st.session_state.history)
        except ConfigurationError as error:
            ar = bool(ARABIC.search(question))
            answer = Answer("تحقق من إعدادات موفر النموذج وقاعدة البيانات."
                            if ar else str(error), "ar" if ar else "en", "error")
    st.session_state.history.append((question, answer))
    st.rerun()
