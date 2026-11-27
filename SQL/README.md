# Eriscope | SQL

SQL Server analysis of US flight performance, including arrival and departure punctuality, cancellations, diversions, airline performance, monthly trends and reported delay causes.

## Repository structure

- `Schema/`: source schema inspection and sample queries.
- `Validation/`: source checks and airport reference quality checks.
- `Analysis/`: read-only analytical queries and KPI calculations.
- `Results/`: reference outputs from project analysis and Power BI validation (TSV).
- `KPI_Definitions.md`: business rules and calculation conventions.

## Prerequisites

Microsoft SQL Server, a populated `Depi_Flights` database, `dbo.flights_analysis_ready`, `dbo.airports_reference`, and `bi.vw_PowerBI_Flights`. The source view must include the eligibility flags, cancellation reason and analytical columns referenced by the queries.

## Execution

1. Inspect the source objects using `Schema/`.
2. Run `Validation/preflight.sql` and confirm the required columns and eligibility rules. Run the remaining validation scripts.
3. Run each query in `Analysis/` independently.
4. Compare the outputs with `Results/` using identical filters. SQL rates are percentages; Power BI rates are decimal fractions. Compare rounded values at matching precision.

## Scope and verification

This folder contains the SQL analysis layer, not a standalone database installer. Original import, cleaning and source-view creation scripts are unavailable and are not included. Analytical queries were assembled from the project KPI definitions; they have not been executed against the live database in this packaging step. Reference outputs are historical, not fresh test results. Departure analysis is an additional query based on the documented KPI rules. DAX belongs in the separate Power BI folder.
