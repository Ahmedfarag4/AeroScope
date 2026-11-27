# Established KPI definitions

- Total Flights: count of all flight records in the active filter context.
- Eligible Flights: flights with ARRIVAL_KPI_ELIGIBLE = TRUE().
- On-Time Flights: eligible arrivals with ARRIVAL_DELAY < 15 minutes (including early arrivals).
- Delayed Flights: eligible arrivals with ARRIVAL_DELAY >= 15 minutes.
- On-Time Arrival Rate: On-Time Flights / Eligible Flights.
- Arrival Delay Rate: Delayed Flights / Eligible Flights.
- Cancelled Flights: count of flights with CANCELLED = TRUE().
- Cancellation Rate: Cancelled Flights / Total Flights.
- Diverted Flights: count of flights with DIVERTED = 1.
- Diversion Rate: Diverted Flights / Total Flights.
- Average Arrival Delay: signed mean ARRIVAL_DELAY among eligible arrivals, including negative minutes.
- Departure Eligible Flights: flights with DEPARTURE_KPI_ELIGIBLE = TRUE().
- On-Time Departure Flights: eligible departures with DEPARTURE_DELAY < 15 minutes.
- Delayed Departure Flights: eligible departures with DEPARTURE_DELAY >= 15 minutes.
- Departure Delay Rate: Delayed Departure Flights / Departure Eligible Flights.
- On-Time Departure Rate: On-Time Departure Flights / Departure Eligible Flights.
- Average Departure Delay: signed mean DEPARTURE_DELAY among eligible departures.
- Average Late Arrival Delay: mean ARRIVAL_DELAY among eligible arrivals with ARRIVAL_DELAY >= 15 minutes.
- Reported delay causes: positive reported minutes by cause among eligible arrivals delayed at least 15 minutes. A flight may belong to multiple cause categories.
- Cancellation reason composition: number of cancelled flights by reason / all cancellations in the current non-reason filter context.
- Routes are directional. Severe delays at 120+ minutes are a subset of 60+ minute delays, not additive groups.

The Power BI rates are decimal fractions; SQL validation rates were displayed as percentages. No change to denominators, thresholds or eligibility rules is intended.
