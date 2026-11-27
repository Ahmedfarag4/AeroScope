-- Departure performance and severe arrival delays.
USE [Depi_Flights];
GO
WITH k AS (
    SELECT COUNT_BIG(CASE WHEN DEPARTURE_KPI_ELIGIBLE = 1 THEN 1 END) AS EligibleDepartures,
           COUNT_BIG(CASE WHEN DEPARTURE_KPI_ELIGIBLE = 1 AND DEPARTURE_DELAY < 15 THEN 1 END) AS OnTimeDepartures,
           COUNT_BIG(CASE WHEN DEPARTURE_KPI_ELIGIBLE = 1 AND DEPARTURE_DELAY >= 15 THEN 1 END) AS DelayedDepartures,
           AVG(CASE WHEN DEPARTURE_KPI_ELIGIBLE = 1 THEN CAST(DEPARTURE_DELAY AS decimal(19,6)) END) AS AverageDepartureDelay,
           COUNT_BIG(CASE WHEN ARRIVAL_KPI_ELIGIBLE = 1 AND ARRIVAL_DELAY >= 60 THEN 1 END) AS ArrivalDelays60Plus,
           COUNT_BIG(CASE WHEN ARRIVAL_KPI_ELIGIBLE = 1 AND ARRIVAL_DELAY >= 120 THEN 1 END) AS ArrivalDelays120Plus
    FROM bi.vw_PowerBI_Flights
)
SELECT k.*,
       CAST(100.0 * OnTimeDepartures / NULLIF(EligibleDepartures, 0) AS decimal(12,2)) AS OnTimeDepartureRatePct,
       CAST(100.0 * DelayedDepartures / NULLIF(EligibleDepartures, 0) AS decimal(12,2)) AS DepartureDelayRatePct
FROM k;
