# SQL Data Handoff

Files in `data/processed/`:
- `flights_analysis_ready.csv`: standardized flight data and analysis flags (5,819,079 rows).
- `airlines_reference.csv`: airlines lookup.
- `airports_reference.csv`: airports lookup.
- `data_dictionary.csv`: field definitions for the exported flight data.

Import the three CSV files as tables in your SQL database. Use `FLIGHT_DATE` as a date and the four `*_CLEAN` values as time strings (HH:MM). For arrival-delay KPIs, filter `ARRIVAL_KPI_ELIGIBLE = 1`; for the cancellation rate, divide cancelled flights by all flight rows.

Cleaning decisions: preserved all source flight rows and structural NULLs, kept negative and extreme delays, did not remove potential duplicate keys, and mapped October airport IDs using the documented reference. The mapping for Airport ID `15497` remains provisional (28 affected rows), and needs historical verification.

The existing `flights.db` was generated from an earlier export and does not automatically contain the new columns. Re-import `flights_analysis_ready.csv` if SQL analysis needs these fields.
