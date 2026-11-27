-- Flight performance analysis | Microsoft SQL Server
USE [Depi_Flights];
GO
WITH k AS (
 SELECT YEAR(FLIGHT_DATE) AS [Flight Year],
        MONTH(FLIGHT_DATE) AS [Flight Month],
        COUNT_BIG(*) AS [Total Flights],
        COUNT_BIG(CASE WHEN ARRIVAL_KPI_ELIGIBLE=1 THEN 1 END) AS [Eligible Flights],
        COUNT_BIG(CASE WHEN ARRIVAL_KPI_ELIGIBLE=1 AND ARRIVAL_DELAY<15 THEN 1 END) AS [On-Time Flights],
        COUNT_BIG(CASE WHEN ARRIVAL_KPI_ELIGIBLE=1 AND ARRIVAL_DELAY>=15 THEN 1 END) AS [Delayed Flights],
        COUNT_BIG(CASE WHEN CANCELLED=1 THEN 1 END) AS [Cancelled Flights],
        COUNT_BIG(CASE WHEN DIVERTED=1 THEN 1 END) AS [Diverted Flights],
        AVG(CASE WHEN ARRIVAL_KPI_ELIGIBLE=1 THEN CAST(ARRIVAL_DELAY AS decimal(19,6)) END) AS [Average Arrival Delay],
        AVG(CASE WHEN ARRIVAL_KPI_ELIGIBLE=1 AND ARRIVAL_DELAY>=15 THEN CAST(ARRIVAL_DELAY AS decimal(19,6)) END) AS [Average Late Arrival Delay]
 FROM bi.vw_PowerBI_Flights
 GROUP BY YEAR(FLIGHT_DATE), MONTH(FLIGHT_DATE)
)
SELECT k.*,
 CAST(100.0 * [On-Time Flights] / NULLIF([Eligible Flights],0) AS decimal(12,2)) AS [On-Time Arrival Rate (%)],
 CAST(100.0 * [Delayed Flights] / NULLIF([Eligible Flights],0) AS decimal(12,2)) AS [Arrival Delay Rate (%)],
 CAST(100.0 * [Cancelled Flights] / NULLIF([Total Flights],0) AS decimal(12,2)) AS [Cancellation Rate (%)],
 CAST(100.0 * [Diverted Flights] / NULLIF([Total Flights],0) AS decimal(12,2)) AS [Diversion Rate (%)]
FROM k ORDER BY [Flight Year], [Flight Month];
