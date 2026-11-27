# AeroScope | Flight Delays and Cancellations Analysis

DEPI Data Analysis Track — Round 5. Descriptive and diagnostic analysis of 2015 US domestic flights using Python, SQL Server and Power BI.

![Executive overview](Power_BI/Screenshots/Dark/01_Executive_Overview.png)

## Project structure

| Component | Purpose |
|---|---|
| [Data](Data/README.md) | Dataset sources and setup |
| [Python](Python/README.md) | Cleaning, exploration and validation |
| [SQL](SQL/README.md) | Analytical queries and KPI reference results |
| [Power BI](Power_BI/README.md) | Interactive report and 14 dark/light screenshots |
| [Documentation](Documentation/Project_Documentation.pdf) | Original project planning and requirements |

## Dataset access

- [Original Kaggle dataset](https://www.kaggle.com/datasets/usdot/flight-delays/data)
- [Raw and processed data archive (Google Drive)](https://drive.google.com/file/d/1nFd6_Jun76yDDsNjjq8ahTQboqmt0P1p/view)

## Reported results

The supplied validation reports record 5,819,079 flights, an arrival delay rate of 18.61% among eligible completed flights, and a cancellation rate of 1.54%. Arrival delays are classified at 15 minutes or more. These are historical project results, not a new execution.

## Getting started

Download the data and follow the Python setup instructions, then consult SQL prerequisites. Open [AeroScope.pbix](Power_BI/AeroScope.pbix) in Power BI Desktop. The report gallery is available without Power BI. The SQL package is not a standalone database installer; the airport mapping input is not bundled. Refresh and full pipeline execution have not been independently verified.

Presentation is not included in this repository.
