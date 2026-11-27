USE [Depi_Flights];
GO

SELECT TOP (1000) *
FROM bi.vw_PowerBI_Flights
ORDER BY FLIGHT_DATE;
