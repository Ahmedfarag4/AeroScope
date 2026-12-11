"""Shared schedule-only features, chronological partitions and target definitions."""
from dataclasses import dataclass
from datetime import date, time
import re

import numpy as np
import pandas as pd

from .dataset import SCHEDULE


CATEGORICAL = ("airline", "origin", "destination", "route", "time_band", "day_of_week")
FEATURES = (*CATEGORICAL, "month_sin", "month_cos", "distance")
TASKS = ("delay", "cancellation", "duration")
BANDS = ("Night", "Morning", "Afternoon", "Evening")
TRAIN_MONTHS = tuple(range(1, 9))
MODEL_MONTH = 9
DECISION_MONTH = 10
TEST_MONTHS = (11, 12)
SAMPLE_MODULUS = 8
REQUIRED = ("airline", "origin", "destination", "flight_date", "departure_time")
CODE = re.compile(r"[A-Z0-9]{3,6}")


def partition(dates):
    """September chooses the model; separate October dates fit calibration and thresholds."""
    month = dates.dt.month.to_numpy()
    day = dates.dt.day.to_numpy()
    year = dates.dt.year.to_numpy()
    return np.select([
        (year == 2015) & (month <= 8), (year == 2015) & (month == 9),
        (year == 2015) & (month == 10) & (day <= 15), (year == 2015) & (month == 10),
        (year == 2015) & (month >= 11),
    ], ["train", "selection", "calibration", "decision", "test"], default="invalid")


def train_sample(frame):
    dates = pd.to_datetime(frame["flight_date"], errors="raise")
    if not np.all(partition(dates) == "train"):
        raise ValueError("Run training sampling only on January–August rows.")
    # Group identical schedule features consistently even if SQL changes its physical row order.
    hashed = pd.util.hash_pandas_object(
        frame[["flight_date", "airline", "origin", "destination", "time_band"]],
        index=False, hash_key="aeroscope-v3-015",
    ).to_numpy()
    return frame.loc[hashed % SAMPLE_MODULUS == 0]


def eligible_targets(frame):
    cancelled = frame["cancelled"]
    signed = pd.to_numeric(frame["arrival_delay"]).to_numpy(dtype=np.float64, na_value=np.nan)
    eligible = (frame["arrival_eligible"].eq(True).fillna(False) & cancelled.eq(False).fillna(False)
                & frame["diverted"].eq(False).fillna(False)).to_numpy(dtype=bool) & np.isfinite(signed)
    cancellation = cancelled.to_numpy(dtype=np.float64, na_value=np.nan)
    return {
        "delay": np.where(eligible, signed >= 15, np.nan).astype(np.float32),
        "cancellation": cancellation.astype(np.float32),
        "duration": np.where(eligible, signed, np.nan).astype(np.float32),
    }


def routes(frame):
    return frame["origin"].astype("string") + "-" + frame["destination"].astype("string")


def fit_schedule(frame):
    dates = pd.to_datetime(frame["flight_date"], errors="raise")
    if not np.all(partition(dates) == "train") or frame.empty:
        raise ValueError("Fit the feature schema on a nonempty January–August training frame.")
    route = routes(frame)
    counts = route.value_counts().rename_axis("route").reset_index(name="n")
    frequent = counts.sort_values(["n", "route"], ascending=[False, True]).head(512)["route"].tolist()
    valid_distance = pd.to_numeric(frame["distance"]).where(frame["distance"].between(1, 6000))
    route_distance = valid_distance.groupby(route).median().dropna()
    return {
        "categories": {
            **{name: sorted(frame[name].dropna().unique().tolist()) for name in ("airline", "origin", "destination")},
            "route": frequent, "time_band": list(BANDS), "day_of_week": list(range(7)),
        },
        "route_distance": {name: int(round(value)) for name, value in route_distance.items()},
    }


def matrix(frame, schema):
    schedule = frame.loc[:, SCHEDULE]
    dates = pd.to_datetime(schedule["flight_date"], errors="raise")
    if dates.isna().any() or not dates.dt.year.eq(2015).all():
        raise ValueError("Expected valid 2015 flight dates.")
    values = np.empty((len(schedule), len(FEATURES)), dtype=np.float32)
    categorical = {
        "airline": schedule["airline"], "origin": schedule["origin"], "destination": schedule["destination"],
        "route": routes(schedule), "time_band": schedule["time_band"], "day_of_week": dates.dt.day_of_week,
    }
    for i, name in enumerate(CATEGORICAL):
        values[:, i] = pd.Index(schema["categories"][name]).get_indexer(categorical[name])
    angle = 2 * np.pi * (dates.dt.month.to_numpy() - 1) / 12
    values[:, -3], values[:, -2] = np.sin(angle), np.cos(angle)
    miles = pd.to_numeric(schedule["distance"]).to_numpy(dtype=np.float32, na_value=np.nan)
    values[:, -1] = np.where((miles >= 1) & (miles <= 6000), miles, np.nan)
    return values


class InvalidScenario(ValueError):
    def __init__(self, fields):
        self.fields = tuple(fields)
        super().__init__(", ".join(self.fields))


@dataclass(frozen=True)
class Scenario:
    airline: str
    origin: str
    destination: str
    flight_date: date
    departure_time: time
    distance: int | None

    @classmethod
    def parse(cls, payload):
        if not isinstance(payload, dict) or set(payload) - {*REQUIRED, "distance"}:
            raise InvalidScenario(REQUIRED)
        errors = []
        codes = {}
        for field in ("airline", "origin", "destination"):
            candidate = payload.get(field)
            normalized = candidate.strip().upper() if isinstance(candidate, str) and len(candidate) <= 16 else ""
            if not (re.fullmatch(r"[A-Z0-9]{2}", normalized) if field == "airline" else CODE.fullmatch(normalized)):
                errors.append(field)
            codes[field] = normalized
        if codes["origin"] and codes["origin"] == codes["destination"]:
            errors.append("destination")
        try:
            value = payload.get("flight_date")
            if not isinstance(value, str) or not re.fullmatch(r"2015-\d{2}-\d{2}", value):
                raise ValueError
            flight_date = date.fromisoformat(value)
        except ValueError:
            errors.append("flight_date")
        try:
            value = payload.get("departure_time")
            if not isinstance(value, str) or not re.fullmatch(r"\d{2}:\d{2}", value):
                raise ValueError
            departure_time = time.fromisoformat(value)
        except ValueError:
            errors.append("departure_time")
        distance = payload.get("distance")
        if distance is not None and (type(distance) is not int or not 1 <= distance <= 6000):
            errors.append("distance")
        if errors:
            raise InvalidScenario(dict.fromkeys(errors))
        return cls(**codes, flight_date=flight_date, departure_time=departure_time, distance=distance)

    @property
    def route(self):
        return f"{self.origin}-{self.destination}"

    def schedule(self, route_distance):
        distance = self.distance if self.distance is not None else route_distance.get(self.route)
        return {
            "flight_date": self.flight_date, "airline": self.airline, "origin": self.origin,
            "destination": self.destination, "time_band": BANDS[self.departure_time.hour // 6], "distance": distance,
        }
