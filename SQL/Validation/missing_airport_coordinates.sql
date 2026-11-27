USE [Depi_Flights];
GO

SELECT
    IATA_CODE,
    AIRPORT,
    CITY,
    STATE,
    COUNTRY,
    LATITUDE,
    LONGITUDE,

    CASE
        WHEN LATITUDE IS NULL
          OR LONGITUDE IS NULL
            THEN 'Missing Coordinates'

        WHEN LATITUDE NOT BETWEEN -90 AND 90
          OR LONGITUDE NOT BETWEEN -180 AND 180
            THEN 'Invalid Coordinates'

        ELSE 'Valid'
    END AS Coordinate_Status

FROM dbo.airports_reference

WHERE LATITUDE IS NULL
   OR LONGITUDE IS NULL
   OR LATITUDE NOT BETWEEN -90 AND 90
   OR LONGITUDE NOT BETWEEN -180 AND 180;
