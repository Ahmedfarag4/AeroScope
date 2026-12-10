# AeroScope | Flight Delays and Cancellations Analysis

DEPI Data Analysis Track — Round 5. Descriptive and diagnostic analysis of 2015 US domestic flights using Python, SQL Server and Power BI.

![Executive overview](Power_BI/Screenshots/Dark/01_Executive_Overview.png)

## AeroScope AI

AeroScope AI is a local Streamlit app for asking questions about 2015 US domestic flights in English or Arabic. Ask for executive KPIs, airline and airport comparisons, monthly trends, route rankings, or cancellation and delay reasons. Follow-up questions reuse the recent conversation. Each analytical answer includes its result table and inspectable SQL.

### Screenshots

![Dark-theme executive overview showing 5,819,079 flights, an 18.61% arrival delay rate, and a 1.54% cancellation rate](AI_Agent/screenshots/executive-overview.jpg)

![Light-theme Arabic airline comparison showing the on-time arrival rates for Delta and American Airlines](AI_Agent/screenshots/arabic-airline-comparison.jpg)

### Architecture

```mermaid
flowchart LR
    Chat[Streamlit chat] --> Provider[Tool-calling LLM]
    Provider --> Plan[Validated analytical plan]
    Plan --> SQL[Parameterized T-SQL]
    SQL --> Views[SQL Server analytical views]
    Views --> Answer[Answer and supporting table]
```

The provider receives the question and recent conversation context. AeroScope validates the returned plan and executes a parameterized query through a dedicated read-only SQL account. The app formats the SQL results locally. The KPI definitions follow the original project references. [KPI definitions](SQL/KPI_Definitions.md)

### Install and run

Use Python 3.11 or newer, SQL Server with columnstore support, and Microsoft ODBC Driver 18. From the repository root in PowerShell, install the app in a virtual environment and create its local environment file if needed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r AI_Agent/requirements.txt
if (-not (Test-Path AI_Agent/.env)) { Copy-Item AI_Agent/.env.example AI_Agent/.env }
```

For a new database, import the project's prepared CSVs, then provision a dedicated reader. Configure the database settings and an OpenAI-compatible provider in the ignored `AI_Agent/.env` file. The setup guide includes the import command, authentication options, and provider key instructions. [AeroScope AI setup](AI_Agent/README.md)

```powershell
.\.venv\Scripts\python.exe -m streamlit run AI_Agent/app.py --server.address 127.0.0.1
```

The app is normally available at [http://127.0.0.1:8501](http://127.0.0.1:8501). The final Phase 1 reliability run matched all 33 live questions through the dedicated reader. Timings, earlier failures, and reproducible test commands are in the [verification report](AI_Agent/VERIFICATION.md) and [setup guide](AI_Agent/README.md#test).

### Limitations

- The dataset covers 2015 US domestic flights. Airport ID 15497 uses a provisional historical mapping.
- Queries use the supported KPIs and up to two grouping dimensions. They return at most 100 rows by default, and route direction matters.
- Question interpretation depends on the configured model. Free provider quotas can limit request throughput. Conversation context lasts for the current Streamlit session.

## Project structure

| Component | Purpose |
|---|---|
| [AeroScope AI](AI_Agent/README.md) | Historical analytics chat, SQL Server import, and verification |
| [Data](Data/README.md) | Dataset sources and setup |
| [Python](Python/README.md) | Cleaning, exploration and validation |
| [SQL](SQL/README.md) | Analytical queries and KPI reference results |
| [Power BI](Power_BI/README.md) | Interactive report and 14 dark/light screenshots |
| [Documentation](Documentation/Project_Documentation.pdf) | Original project planning and requirements |

## Dataset access

- [Original Kaggle dataset](https://www.kaggle.com/datasets/usdot/flight-delays/data)
- [Raw and processed data archive (Google Drive)](https://drive.google.com/file/d/1nFd6_Jun76yDDsNjjq8ahTQboqmt0P1p/view)

## Reported results

The Phase 1 SQL Server import reproduced the original historical results of 5,819,079 flights, an 18.61% arrival delay rate among eligible completed flights, and a 1.54% cancellation rate. Arrival delays are classified at 15 minutes or more. [Verification report](AI_Agent/VERIFICATION.md)

## Getting started

Download the data and follow the Python setup instructions, then consult SQL prerequisites. Open [AeroScope.pbix](Power_BI/AeroScope.pbix) in Power BI Desktop. The report gallery is available without Power BI. The [AeroScope AI setup](AI_Agent/README.md) provides a database importer for the analysis-ready CSV. The airport mapping input for regenerating the export is distributed separately. See the [Phase 1 verification report](AI_Agent/VERIFICATION.md) for current verification status.

Presentation is not included in this repository.
