# AeroScope | Flight Delays and Cancellations Analysis

## Project Overview

AeroScope is a DEPI Data Analysis Track Round 5 project that analyzes 2015 US domestic flights using Python, SQL Server, and Power BI. Explore the interactive report in Power BI Desktop or ask questions about the same historical data in the AeroScope AI chat.

The dataset contains 5,819,079 flights. Among eligible completed flights, 18.61% arrived at least 15 minutes late. The overall cancellation rate was 1.54%. [KPI definitions](SQL/KPI_Definitions.md)

## Project Architecture

| Component | Purpose |
| --- | --- |
| [Data](Data/README.md) | Dataset sources and setup |
| [Python](Python/README.md) | Cleaning, exploration, and validation |
| [SQL](SQL/README.md) | Analytical queries and KPI reference results |
| [Power BI](Power_BI/README.md) | Interactive report and its dark and light dashboard pages |
| [AeroScope AI](AI_Agent/README.md) | Historical analytics chat, SQL Server import, and verification |
| [Documentation](Documentation/Project_Documentation.pdf) | Original project planning and requirements |

```mermaid
flowchart LR
    Chat[Streamlit chat] --> Provider[Tool-calling LLM]
    Provider --> Plan[Validated analytical plan]
    Plan --> SQL[Parameterized T-SQL]
    SQL --> Views[SQL Server analytical views]
    Views --> Answer[Answer and supporting table]
```

The provider receives the question and recent conversation context. AeroScope validates the returned plan and executes a parameterized query through a dedicated read-only SQL account. The app formats the SQL results locally using the original project KPI definitions.

## Power BI Dashboards — Dark Mode

### Executive Overview

![Executive Overview dashboard in dark mode](Power_BI/Screenshots/Dark/01_Executive_Overview.png)

### Airline Performance

![Airline Performance dashboard in dark mode](Power_BI/Screenshots/Dark/02_Airline_Performance.png)

### Time Trends

![Time Trends dashboard in dark mode](Power_BI/Screenshots/Dark/03_Time_Trends.png)

### Airports & Geography

![Airports and Geography dashboard in dark mode](Power_BI/Screenshots/Dark/04_Airports_Geography.png)

### Routes & Network

![Routes and Network dashboard in dark mode](Power_BI/Screenshots/Dark/05_Routes_Network.png)

### Delay & Cancellation Reasons

![Delay and Cancellation Reasons dashboard in dark mode](Power_BI/Screenshots/Dark/06_Delay_Cancellation.png)

### Insights & Methodology

![Insights and Methodology dashboard in dark mode](Power_BI/Screenshots/Dark/07_Insights_Methodology.png)

## Power BI Dashboards — Light Mode

### Executive Overview

![Executive Overview dashboard in light mode](Power_BI/Screenshots/Light/01_Executive_Overview.png)

### Airline Performance

![Airline Performance dashboard in light mode](Power_BI/Screenshots/Light/02_Airline_Performance.png)

### Time Trends

![Time Trends dashboard in light mode](Power_BI/Screenshots/Light/03_Time_Trends.png)

### Airports & Geography

![Airports and Geography dashboard in light mode](Power_BI/Screenshots/Light/04_Airports_Geography.png)

### Routes & Network

![Routes and Network dashboard in light mode](Power_BI/Screenshots/Light/05_Routes_Network.png)

### Delay & Cancellation Reasons

![Delay and Cancellation Reasons dashboard in light mode](Power_BI/Screenshots/Light/06_Delay_Cancellation.png)

### Insights & Methodology

![Insights and Methodology dashboard in light mode](Power_BI/Screenshots/Light/07_Insights_Methodology.png)

## AI Aviation Intelligence Agent

AeroScope AI is a local Streamlit app for asking questions about 2015 US domestic flights in English or Arabic. Ask for executive KPIs, airline and airport comparisons, monthly trends, route rankings, or cancellation and delay reasons. Follow-up questions reuse the recent conversation. Each analytical answer includes its result table and inspectable SQL.

Phase 2 adds interactive Plotly charts, exact delay percentiles, correlation and anomaly detection, and historical decision support. Download verified results as CSV or Excel, save the selected chart as a PNG, or generate an English or Arabic PDF report. [Phase 2 usage and methods](AI_Agent/README.md#phase-2-analysis-and-exports)

Phase 3 adds a Predictive Intelligence workspace for historical schedule scenarios. Three experimental local models estimate arrival-delay risk, cancellation risk, and signed arrival delay through the form and bilingual chat. Their intended use is exploration of the 2015 dataset. Cancellation review precision was 2.90%, and the nominal 90% delay interval covered 85.38% of held-out outcomes. [Setup](AI_Agent/README.md#phase-3-predictive-intelligence) · [Model card](AI_Agent/ml/MODEL_CARD.md)

### Limitations

- The dataset covers 2015 US domestic flights. Airport ID 15497 uses a provisional historical mapping.
- Queries use the supported KPIs and up to two grouping dimensions. They return at most 100 rows by default, and route direction matters.
- Question interpretation depends on the configured model. Free provider quotas can limit request throughput. Conversation context lasts for the current Streamlit session.

## AI Agent Screenshots

![Dark-theme executive overview showing 5,819,079 flights, an 18.61% arrival delay rate, and a 1.54% cancellation rate](AI_Agent/screenshots/executive-overview.jpg)

![Light-theme Arabic airline comparison showing the on-time arrival rates for Delta and American Airlines](AI_Agent/screenshots/arabic-airline-comparison.jpg)

![Dark-mode Phase 2 chart of monthly flight volume](AI_Agent/screenshots/phase2-monthly-trend.jpg)

![Light-mode Phase 2 Arabic heatmap comparing monthly flight counts for American Airlines and Delta](AI_Agent/screenshots/phase2-arabic-heatmap.jpg)

![Phase 3 historical flight scenario with arrival-delay risk, cancellation risk, and signed delay estimate](AI_Agent/screenshots/phase3-prediction.jpg)

![Light-mode Phase 3 arrival-delay evaluation with held-out metrics and confusion matrix](AI_Agent/screenshots/phase3-evaluation.jpg)

## Technologies Used

- Python for data preparation, analysis, and the AI Agent
- SQL Server and T-SQL for analytical queries and read-only data access
- Power BI and DAX for the interactive report
- Streamlit and an OpenAI-compatible tool-calling provider for the chat interface
- LightGBM and scikit-learn for local schedule modeling, calibration, and evaluation

## Installation and Usage

### Dataset and Power BI

Download the data, follow the Python setup instructions, and consult the SQL prerequisites. Open `AeroScope.pbix` in Power BI Desktop. The airport mapping input for regenerating the analysis-ready export is distributed separately. [Python setup](Python/README.md) · [SQL prerequisites](SQL/README.md) · [Power BI report](Power_BI/AeroScope.pbix)

- [Original Kaggle dataset](https://www.kaggle.com/datasets/usdot/flight-delays/data)
- [Raw and processed data archive (Google Drive)](https://drive.google.com/file/d/1nFd6_Jun76yDDsNjjq8ahTQboqmt0P1p/view)

### AI Agent setup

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

Open the app at [http://127.0.0.1:8501](http://127.0.0.1:8501).

## Testing and Validation

The Phase 1 SQL Server import reproduced the historical flight total, arrival delay rate, and cancellation rate reported above. The final Phase 1 reliability run matched **33 of 33 live questions** through the dedicated read-only account. The verification report includes timings, SQL permission checks, and bilingual and multi-turn results. [Verification report](AI_Agent/VERIFICATION.md) · [Test commands](AI_Agent/README.md#test)

Phase 2 adds chart, statistics, report and export regressions, with separate live provider checks. [Phase 2 verification report](AI_Agent/VERIFICATION_PHASE2.md)

Phase 3 evaluates models on an untouched November–December 2015 test split and records class imbalance, calibration, baseline comparisons, subgroup error, and inference performance. [Phase 3 verification report](AI_Agent/VERIFICATION_PHASE3.md)
