# Eriscope | Python Data Preparation

Python notebooks for understanding, auditing, cleaning, exploring and preparing the 2015 US flight dataset for SQL analysis.

## Setup

Install dependencies with `pip install -r Python/requirements.txt` from the repository root. Launch JupyterLab and run notebooks with their working directory set to `Python/Notebooks`. The notebooks expect the following sibling directory structure (case sensitive):

```text
Data/
  raw/flights.csv
  raw/airlines.csv
  raw/airports.csv
  reference/airport_id_to_iata_task04_candidate.csv
  processed/
Python/
  Notebooks/
  Reports/
  Reference/
```

Raw source: https://www.kaggle.com/datasets/usdot/flight-delays/data

The airport mapping CSV is a required external input and is not included. Large datasets are not bundled. Reference contains the supplied exported lookup tables and data dictionary, not the airport mapping input.

## Execution order

1. Data understanding
2. Initial exploratory analysis
3. Data quality audit
4. Data cleaning and feature engineering (writes flights_cleaned.csv)
5. Exploratory data analysis
6. Database design and import (optional SQLite prototype; not the final SQL Server database)
7. Analysis-ready export (writes flights_analysis_ready.csv, lookup tables and data dictionary)

## Reported validation baseline

- Total flights: 5,819,079
- Completed / arrival KPI eligible: 5,714,008
- Cancelled: 89,884; diverted: 15,187
- Arrival delay rate (15+ minutes): 18.61%; cancellation rate: 1.54%
- Airport ID 15497 mapping remains provisional (28 rows).

All source rows, structural nulls, extreme delays and potential duplicate keys were retained according to the supplied reports. See Reports for details. The analysis-ready export, not the earlier SQLite database, is the intended input to SQL analysis.

## Verification

Notebook source paths were adapted to the repository layout. Existing notebook outputs and reports are retained as historical results; notebooks have not been rerun against the full datasets. Dependency versions are not pinned because the original environment was not supplied.
