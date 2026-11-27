-- Flight performance analysis | Microsoft SQL Server
USE [Depi_Flights];
GO
SELECT r.Reason, COUNT_BIG(*) AS [Flights With Reported Reason],
 SUM(CAST(r.Minutes AS decimal(19,2))) AS [Reported Reason Minutes],
 AVG(CAST(r.Minutes AS decimal(19,6))) AS [Average Reported Reason Minutes]
FROM bi.vw_PowerBI_Flights f
CROSS APPLY (VALUES ('Late aircraft',f.LATE_AIRCRAFT_DELAY),('Airline',f.AIRLINE_DELAY),('Air system',f.AIR_SYSTEM_DELAY),('Weather',f.WEATHER_DELAY),('Security',f.SECURITY_DELAY)) r(Reason,Minutes)
WHERE f.ARRIVAL_KPI_ELIGIBLE=1 AND f.ARRIVAL_DELAY>=15 AND r.Minutes>0
GROUP BY r.Reason;
