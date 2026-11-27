USE [Depi_Flights];
GO

WITH UsedAirports AS (
    SELECT ORIGIN_AIRPORT AS AirportCode
    FROM dbo.flights_analysis_ready

    UNION

    SELECT DESTINATION_AIRPORT
    FROM dbo.flights_analysis_ready
)
SELECT
    (SELECT COUNT(*)
     FROM dbo.airports_reference)
        AS Reference_Rows,

    (SELECT COUNT(DISTINCT IATA_CODE)
     FROM dbo.airports_reference)
        AS Unique_Airport_Codes,

    (SELECT COUNT(*)
     FROM dbo.airports_reference
     WHERE LATITUDE IS NULL
        OR LONGITUDE IS NULL
        OR LATITUDE NOT BETWEEN -90 AND 90
        OR LONGITUDE NOT BETWEEN -180 AND 180)
        AS Invalid_Coordinates,

    (SELECT COUNT(*)
     FROM UsedAirports u
     WHERE NOT EXISTS (
         SELECT 1
         FROM dbo.airports_reference a
         WHERE a.IATA_CODE = u.AirportCode
     ))
        AS Unmatched_Airport_Codes;
