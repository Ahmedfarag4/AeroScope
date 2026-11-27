-- Flight performance analysis | Microsoft SQL Server
USE [Depi_Flights];
GO
WITH k AS (SELECT CANCELLATION_REASON, COUNT_BIG(*) AS CancelledFlights
FROM bi.vw_PowerBI_Flights WHERE CANCELLED=1 GROUP BY CANCELLATION_REASON)
SELECT *, 100.0*CancelledFlights/NULLIF(SUM(CancelledFlights) OVER (),0) AS ReasonSharePct FROM k;
