"""Representative questions backed by the original, independently produced TSVs."""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "SQL" / "Results"


def reference(name):
    with (BASE / f"{name}.tsv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def cases():
    overall = reference("overall_sql_results")[0]
    for question, metric, column in (
        ("How many flights were there?", "flights", "Total Flights"),
        ("كم رحلة اكتملت؟", "completed", "Completed Flights"),
        ("How many arrivals were KPI eligible?", "arrival_eligible", "Eligible Flights"),
        ("How many eligible arrivals were on time?", "on_time_arrivals", "On-Time Flights"),
        ("How many eligible arrivals were late?", "delayed_arrivals", "Delayed Flights"),
        ("What percentage of eligible arrivals was on time?", "on_time_arrival_pct", "On-Time Arrival Rate (%)"),
        ("ما نسبة تأخر الوصول؟", "arrival_delay_pct", "Arrival Delay Rate (%)"),
        ("How many flights were cancelled?", "cancelled", "Cancelled Flights"),
        ("ما نسبة الرحلات الملغاة؟", "cancellation_pct", "Cancellation Rate (%)"),
        ("How many flights were diverted?", "diverted", "Diverted Flights"),
        ("What was the diversion rate?", "diversion_pct", "Diversion Rate (%)"),
        ("What was the signed average arrival delay?", "avg_arrival_minutes", "Average Arrival Delay (min)"),
        ("How late were delayed arrivals on average?", "avg_late_arrival_minutes", "Average Late Arrival Delay (min)"),
    ):
        yield question, {"metrics": [metric]}, [(overall[column],)]

    power_bi = {row["Measure"]: row["Result"] for row in reference("powerbi_validation")}
    for question, metric, column in (
        ("How many airlines operated?", "airlines", "Airlines Count"),
        ("How many directional routes were served?", "routes", "Routes Count"),
        ("How many distinct origin airports?", "origin_airports", "Origin Airports Count"),
        ("How many distinct destination airports?", "destination_airports", "Destination Airports Count"),
        ("What was the signed average departure delay?", "avg_departure_minutes", "Average Departure Delay"),
        ("What percentage of eligible departures left at least 15 minutes late?", "departure_delay_pct", "Departure Delay Rate"),
        ("How many arrivals were delayed at least an hour?", "arrival_60_plus", "Arrival Delays 60+"),
        ("How many arrivals were delayed two hours or more?", "arrival_120_plus", "Arrival Delays 120+"),
        ("How many departures were eligible for the KPI?", "departure_eligible", "Departure Eligible Flights"),
    ):
        value = float(power_bi[column]) * 100 if metric.endswith("_pct") else power_bi[column]
        yield question, {"metrics": [metric]}, [(str(value),)]

    geo = {row["Test"]: row["Result"] for row in reference("geography_validation")}
    yield "How many flights left Florida?", {
        "metrics": ["flights"], "filters": {"origin_state": ["FL"]}}, [(geo["Florida Origin Flights"],)]
    yield "How many flights arrived in New York state?", {
        "metrics": ["flights"], "filters": {"destination_state": ["NY"]}}, [(geo["New York Destination Flights"],)]

    months = reference("monthly_sql_results")
    yield "Show monthly volume and arrival delay rates.", {
        "metrics": ["flights", "arrival_delay_pct"], "group_by": ["month"]}, [
        (r["Month"], r["Total Flights"], r["Arrival Delay Rate (%)"]) for r in months]
    yield "How many flights were cancelled in February?", {
        "metrics": ["cancelled"], "filters": {"month": [2]}}, [(months[1]["Cancelled Flights"],)]
    yield "How many flights were there in calendar Q3?", {
        "metrics": ["flights"], "filters": {"month": [7, 8, 9]}}, [
        (str(sum(int(row["Total Flights"]) for row in months[6:9])),)]
    yield "How many flights were there in meteorological summer?", {
        "metrics": ["flights"], "filters": {"month": [6, 7, 8]}}, [
        (str(sum(int(row["Total Flights"]) for row in months[5:8])),)]
    yield "Which was the busiest month?", {
        "metrics": ["flights"], "group_by": ["month"], "sort": "flights", "direction": "desc", "limit": 1}, [
        (r["Month"], r["Total Flights"]) for r in sorted(months, key=lambda r: int(r["Total Flights"]), reverse=True)[:1]]

    airlines = sorted(reference("airline_sql_results"), key=lambda r: r["Airline"])
    yield "Compare AA and DL by on-time arrival rate.", {
        "metrics": ["on_time_arrival_pct"], "group_by": ["airline"], "filters": {"airline": ["AA", "DL"]}}, [
        (r["Airline"], r["On-Time Arrival Rate (%)"]) for r in airlines if r["Airline"] in {"AA", "DL"}]
    yield "Show the signed mean arrival delay for each airline, grouped by IATA code.", {
        "metrics": ["avg_arrival_minutes"], "group_by": ["airline"]}, [
        (r["Airline"], r["Average Arrival Delay (min)"]) for r in airlines]
    yield "List all cancellation reason counts.", {
        "report": "cancellation_reasons", "metrics": ["cancelled"]}, [
        (r["Code"], r["Cancelled Flights"]) for r in sorted(reference("cancellation_reason_sql_results"), key=lambda r: r["Code"])]
    yield "Rank delay causes by reported minutes.", {
        "report": "delay_reasons", "metrics": ["reported_minutes"], "sort": "reported_minutes", "direction": "desc"}, [
        (r["Reason"], r["Reported Reason Minutes"]) for r in reference("delay_reason_sql_results")]
