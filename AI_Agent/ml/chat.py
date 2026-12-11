"""Route historical prediction questions through fixed tools with scenario validation."""
import json
import re

from ..config import ConfigurationError
from ..provider import ProviderError
from .features import InvalidScenario, REQUIRED, Scenario
from .inference import ModelUnavailable, evaluation, predictor


PREDICT = re.compile(
    r"\b(?:predict(?:ed|ion|ions|ive)?|forecast|delay risk|cancellation risk|model evaluation|"
    r"estimate (?:the )?(?:historical )?(?:arrival delay|delay duration|cancellation risk))\b"
    r"|تنبؤ|توقع|خطر (?:التأخر|الإلغاء)|احتمال (?:التأخر|الإلغاء)|تقييم النموذج", re.I,
)
EVALUATION = re.compile(r"\b(?:evaluation|model performance|evaluation results|model metrics|model comparison)\b|تقييم|أداء النموذج", re.I)
EXPLANATION = re.compile(r"\b(?:explain|explanation|factors|why)\b|اشرح|فسّر|العوامل|لماذا", re.I)
REFERENCE = re.compile(r"\b(?:this|that|previous|above|estimate|prediction|it)\b|ذلك|السابق|التقدير|التنبؤ", re.I)
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
DATE = re.compile(r"(?<!\d)2015-\d{2}-\d{2}(?!\d)")
TIME = re.compile(r"(?<!\d)\d{2}:\d{2}(?!\d)")


def tool(name, description, properties, required):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required, "additionalProperties": False},
    }}


SCENARIO = {
    "type": "object",
    "properties": {
        "airline": {"type": "string", "description": "Two-character carrier code"},
        "origin": {"type": "string", "description": "Origin airport code"},
        "destination": {"type": "string", "description": "Destination airport code"},
        "flight_date": {"type": "string", "description": "Published local schedule date in 2015 (YYYY-MM-DD)"},
        "departure_time": {"type": "string", "description": "Published local departure time (24h HH:MM)"},
        "distance": {"type": "integer", "minimum": 1, "maximum": 6000, "description": "Miles, only when the user supplies it"},
    },
    "required": list(REQUIRED), "additionalProperties": False,
}
TOOLS = [
    tool("predict_scenarios", "Score one to three explicitly specified historical scenarios using local models.",
         {"scenarios": {"type": "array", "items": SCENARIO, "minItems": 1, "maxItems": 3}}, ["scenarios"]),
    tool("prediction_inputs_needed", "Request essential missing or ambiguous input.", {}, []),
]


def previous_prediction(history):
    return next((answer.prediction for _, answer in reversed(history)
                 if answer.prediction and answer.prediction.get("kind") == "scenarios"), None)


def wants_prediction(question, history):
    return bool(PREDICT.search(question)
                or (EVALUATION.search(question) and re.search(r"\bmodels?\b|النموذج", question, re.I))
                or (EXPLANATION.search(question) and REFERENCE.search(question) and previous_prediction(history)))


def input_response(language):
    return (("اذكر رمز شركة الطيران ورمزي مطاري المغادرة والوصول وتاريخ الرحلة بصيغة 2015-MM-DD "
             "ووقت المغادرة المجدول بصيغة HH:MM.") if language == "ar" else
            "Provide the airline code, origin and destination codes, a 2015 date (YYYY-MM-DD), "
            "and the scheduled local departure time (HH:MM).")


def mentioned(payload, question):
    # The validated tool arguments must be anchored to the question, rather than model guesses.
    for field in ("airline", "origin", "destination"):
        value = payload[field]
        if not re.search(r"(?<![A-Z0-9])" + re.escape(value) + r"(?![A-Z0-9])", question, re.I | re.ASCII):
            return False
    if payload["flight_date"] not in DATE.findall(question) or payload["departure_time"] not in TIME.findall(question):
        return False
    if "distance" in payload and not re.search(
        rf"(?<!\d){payload['distance']}\s*(?:mi\b|miles?\b|ميل)", question, re.I
    ):
        return False
    return True


def respond(question, language, history, provider):
    ar = language == "ar"
    normalized = question.translate(ARABIC_DIGITS)
    try:
        if EVALUATION.search(normalized):
            data = {"kind": "evaluation", "tasks": evaluation(predictor().manifest)}
            return ("تقييم النماذج على رحلات نوفمبر وديسمبر 2015." if ar else
                    "Model evaluation on held-out November–December 2015 flights."), data
        previous = previous_prediction(history)
        if previous and EXPLANATION.search(normalized) and not DATE.search(normalized) and not TIME.search(normalized):
            return ("عوامل التقدير التاريخي السابق." if ar else "Factors for the preceding historical estimate."), previous
        if not DATE.search(normalized) or not TIME.search(normalized):
            return input_response(language), None
        messages = [
            {"role": "system", "content": (
                "Select exactly one prediction tool. Parse only flight inputs written explicitly in the user "
                "question, whether English or Arabic. Each scenario needs the airline, two airport codes, "
                "an ISO date in 2015, and a scheduled local time. Use prediction_inputs_needed if anything "
                "is missing or ambiguous. Never invent inputs, run SQL, or give a probability yourself."
            )},
            {"role": "user", "content": normalized},
        ]
        result = provider.complete(messages, TOOLS)
        calls = result.get("tool_calls") if isinstance(result, dict) else None
        if not isinstance(calls, list) or len(calls) != 1:
            return input_response(language), None
        call = calls[0]["function"]
        if call["name"] != "predict_scenarios":
            return input_response(language), None
        data = json.loads(call["arguments"])
        if not isinstance(data, dict) or set(data) != {"scenarios"}:
            return input_response(language), None
        payloads = data["scenarios"]
        if not isinstance(payloads, list) or not 1 <= len(payloads) <= 3:
            return input_response(language), None
        scenarios = [Scenario.parse(payload) for payload in payloads]
        if any(not mentioned(payload, normalized) for payload in payloads):
            return input_response(language), None
        scored = predictor().score(scenarios)
        text = ("تقدير تجريبي لجدول رحلات تاريخي لعام 2015." if ar else
                "Experimental model estimates for historical 2015 flight schedules.")
        return text, {"kind": "scenarios", "rows": scored}
    except ModelUnavailable:
        return ("النماذج المحلية غير جاهزة. راجع تعليمات التدريب." if ar else
                "The local models are unavailable. Follow the Phase 3 training instructions."), None
    except (ProviderError, ConfigurationError):
        return ("تعذر قراءة تفاصيل الرحلة. يمكنك استخدام نموذج الإدخال المحلي." if ar else
                "Flight details could not be parsed. The local prediction form remains available."), None
    except (InvalidScenario, ValueError, KeyError, TypeError, IndexError):
        return input_response(language), None
