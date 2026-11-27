# DAX measure reference

44 historical measure definitions from the supplied SQL/KPI reference package. Not independently verified against the final PBIX model. Optional unconfirmed revisions excluded.

```dax
Total Flights = COUNTROWS(Flights)

Eligible Flights =
CALCULATE(
    COUNTROWS(Flights),
    Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE()
)

On-Time Flights =
CALCULATE(
    COUNTROWS(Flights),
    Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(),
    Flights[ARRIVAL_DELAY] < 15
)

Delayed Flights =
CALCULATE(
    COUNTROWS(Flights),
    Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(),
    Flights[ARRIVAL_DELAY] >= 15
)

On-Time Arrival Rate =
DIVIDE(
    [On-Time Flights],
    [Eligible Flights]
)

Arrival Delay Rate =
DIVIDE(
    [Delayed Flights],
    [Eligible Flights]
)

Cancelled Flights =
CALCULATE(
    COUNTROWS(Flights),
    Flights[CANCELLED] = TRUE()
)

Cancellation Rate =
DIVIDE(
    [Cancelled Flights],
    [Total Flights]
)

Diverted Flights =
CALCULATE(
    COUNTROWS(Flights),
    Flights[DIVERTED] = 1
)

Diversion Rate =
DIVIDE(
    [Diverted Flights],
    [Total Flights]
)

Average Arrival Delay =
CALCULATE(
    AVERAGE(Flights[ARRIVAL_DELAY]),
    Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE()
)

```

```dax
Completed Flights =
CALCULATE(COUNTROWS(Flights), Flights[FLIGHT_STATUS] = "Completed")

Completion Rate =
DIVIDE([Completed Flights], [Total Flights])

Departure Eligible Flights =
CALCULATE(COUNTROWS(Flights), Flights[DEPARTURE_KPI_ELIGIBLE] = TRUE())

On-Time Departure Flights =
CALCULATE(COUNTROWS(Flights), Flights[DEPARTURE_KPI_ELIGIBLE] = TRUE(), Flights[DEPARTURE_DELAY] < 15)

Delayed Departure Flights =
CALCULATE(COUNTROWS(Flights), Flights[DEPARTURE_KPI_ELIGIBLE] = TRUE(), Flights[DEPARTURE_DELAY] >= 15)

On-Time Departure Rate =
DIVIDE([On-Time Departure Flights], [Departure Eligible Flights])

Departure Delay Rate =
DIVIDE([Delayed Departure Flights], [Departure Eligible Flights])

Average Departure Delay =
CALCULATE(AVERAGE(Flights[DEPARTURE_DELAY]), Flights[DEPARTURE_KPI_ELIGIBLE] = TRUE())

Average Late Arrival Delay =
CALCULATE(AVERAGE(Flights[ARRIVAL_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15)

Average Late Departure Delay =
CALCULATE(AVERAGE(Flights[DEPARTURE_DELAY]), Flights[DEPARTURE_KPI_ELIGIBLE] = TRUE(), Flights[DEPARTURE_DELAY] >= 15)

Early Arrival Flights =
CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] < 0)

Early Arrival Rate =
DIVIDE([Early Arrival Flights], [Eligible Flights])

Arrival Delays 60+ Flights =
CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 60)

Arrival Delays 60+ Rate =
DIVIDE([Arrival Delays 60+ Flights], [Eligible Flights])

Arrival Delays 120+ Flights =
CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 120)

Arrival Delays 120+ Rate =
DIVIDE([Arrival Delays 120+ Flights], [Eligible Flights])

Late Arrival Delay Minutes =
CALCULATE(SUM(Flights[ARRIVAL_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15)

Airlines Count =
DISTINCTCOUNT(Flights[AIRLINE])

Routes Count =
DISTINCTCOUNT(Flights[ROUTE])

Origin Airports Count =
DISTINCTCOUNT(Flights[ORIGIN_AIRPORT])

Destination Airports Count =
DISTINCTCOUNT(Flights[DESTINATION_AIRPORT])

Average Scheduled Distance (mi) =
AVERAGE(Flights[DISTANCE])

Cancellation Share of Reasons =
DIVIDE([Cancelled Flights], CALCULATE([Cancelled Flights], REMOVEFILTERS(DimCancellationReason)))

Cancellation Rate by Reason =
DIVIDE([Cancelled Flights], CALCULATE([Total Flights], REMOVEFILTERS(DimCancellationReason)))

Reported Reason Minutes =
VAR ReasonSelected = SELECTEDVALUE(DimDelayReason[Reason])
RETURN
    SWITCH(
        ReasonSelected,
        "Air system", CALCULATE(SUM(Flights[AIR_SYSTEM_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[AIR_SYSTEM_DELAY] > 0),
        "Security", CALCULATE(SUM(Flights[SECURITY_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[SECURITY_DELAY] > 0),
        "Airline", CALCULATE(SUM(Flights[AIRLINE_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[AIRLINE_DELAY] > 0),
        "Late aircraft", CALCULATE(SUM(Flights[LATE_AIRCRAFT_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[LATE_AIRCRAFT_DELAY] > 0),
        "Weather", CALCULATE(SUM(Flights[WEATHER_DELAY]), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[WEATHER_DELAY] > 0)
    )

Flights With Reported Reason =
VAR ReasonSelected = SELECTEDVALUE(DimDelayReason[Reason])
RETURN
    SWITCH(
        ReasonSelected,
        "Air system", CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[AIR_SYSTEM_DELAY] > 0),
        "Security", CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[SECURITY_DELAY] > 0),
        "Airline", CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[AIRLINE_DELAY] > 0),
        "Late aircraft", CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[LATE_AIRCRAFT_DELAY] > 0),
        "Weather", CALCULATE(COUNTROWS(Flights), Flights[ARRIVAL_KPI_ELIGIBLE] = TRUE(), Flights[ARRIVAL_DELAY] >= 15, Flights[WEATHER_DELAY] > 0)
    )

Average Reported Reason Minutes =
DIVIDE([Reported Reason Minutes], [Flights With Reported Reason])

Total Reported Reason Minutes =
SUMX(ALL(DimDelayReason[Reason]), [Reported Reason Minutes])

Share of Reported Reason Minutes =
DIVIDE([Reported Reason Minutes], [Total Reported Reason Minutes])

MoM Arrival Delay Change (pp) =
VAR PrevRate = CALCULATE([Arrival Delay Rate], DATEADD(DimDate[Date], -1, MONTH))
RETURN IF(ISBLANK(PrevRate), BLANK(), ([Arrival Delay Rate] - PrevRate) * 100)

MoM Flight Volume Change % =
VAR PrevFlights = CALCULATE([Total Flights], DATEADD(DimDate[Date], -1, MONTH))
RETURN IF(ISBLANK(PrevFlights), BLANK(), DIVIDE([Total Flights] - PrevFlights, PrevFlights))

Unresolved Origin Airport Flights =
CALCULATE(COUNTROWS(Flights), Flights[ORIGIN_AIRPORT_UNRESOLVED] = "True")

Unresolved Destination Airport Flights =
CALCULATE(COUNTROWS(Flights), Flights[DESTINATION_AIRPORT_UNRESOLVED] = "True")

```