# AeroScope AI

A Streamlit chat application for analyzing 2015 US domestic flights in English or Arabic. It uses the original [SQL KPI definitions](../SQL/KPI_Definitions.md) and [Power BI measure reference](../Power_BI/DAX_Measures.md).

## Install

Use 64-bit Python 3.11 or newer, SQL Server 2017 or newer with columnstore support, and Microsoft ODBC Driver 18 for SQL Server. Run PowerShell commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r AI_Agent/requirements.txt
if (-not (Test-Path AI_Agent/.env)) { Copy-Item AI_Agent/.env.example AI_Agent/.env }
```

## Prepare the database

1. Download the [original AeroScope archive](https://drive.google.com/file/d/1nFd6_Jun76yDDsNjjq8ahTQboqmt0P1p/view). Locate its processed directory and copy `flights_analysis_ready.csv`, `airlines_reference.csv` and `airports_reference.csv` into `Data/processed/`. The analytical import keeps all flight rows and the columns needed by the existing SQL analyses and this app.
2. To regenerate the processed export, get the raw CSVs from the [Kaggle dataset](https://www.kaggle.com/datasets/usdot/flight-delays/data) and use the original airport mapping CSV with notebooks 04 and 07. The archive includes the mapping under its data/reference directory. The [Python setup](../Python/README.md) documents the required layout and dependencies.
3. Set `AEROSCOPE_ADMIN_*` for an administrator who can create a database, run bulk imports and grant database roles. For local SQL Express, `lpc:.\SQLEXPRESS` uses shared memory. If ODBC encryption fails on shared memory, use `AEROSCOPE_ADMIN_ENCRYPT=no` for that local transport. For a remote server, keep encryption enabled and use a server certificate the client trusts. Run the import on the database host or pass a directory whose staging files SQL Server can read using `import --data-dir <path>`.

```powershell
.\.venv\Scripts\python.exe -m AI_Agent.setup_db import
```

The importer checks row counts, lookup integrity and KPI eligibility. It uses a transaction for tables, data, views and grants. A failure can leave an empty newly created database, which the command can reuse. It rejects a target that already contains the flight table. For an isolated import, select a new name with `--database <name>` before `import` and set `AEROSCOPE_DB_NAME` to match.

4. Provision a dedicated SQL Server login in SSMS. On a Windows-authentication-only instance, use a dedicated Windows account and configure `AEROSCOPE_DB_AUTH=windows`. Run Streamlit under that account. On an instance already configured for mixed authentication, use a dedicated SQL login and set `AEROSCOPE_DB_AUTH=sql`, `AEROSCOPE_DB_USER` and `AEROSCOPE_DB_PASSWORD`. Keep the login out of broad server and database roles. Map it to the project's read-only role with the administrative command below.

```powershell
.\.venv\Scripts\python.exe -m AI_Agent.setup_db grant-reader '<dedicated server login>'
```

For a database-scoped reader, a DBA can instead use a contained SQL user. The verified local setup uses mixed authentication, partial containment for the project database, and a user created with a dedicated password and assigned only to `aeroscope_reader`. Set `AEROSCOPE_DB_AUTH=sql` and supply the database name in `AEROSCOPE_DB_NAME` so authentication takes place in that database. The `grant-reader` command above is for existing server logins. [Contained user setup](https://learn.microsoft.com/en-us/sql/relational-databases/security/contained-database-users-making-your-database-portable)

5. Set the application `AEROSCOPE_DB_*` values and use the same transport settings that worked for the administrator. For local shared memory, the application also supports `AEROSCOPE_DB_ENCRYPT=no`.

## Configure the language model and launch

The provider must support native Chat Completions function calling with `tools`, `tool_choice` and `max_completion_tokens`.

| Provider | Model | Base URL | When to use it |
| --- | --- | --- | --- |
| Groq | `openai/gpt-oss-120b` | `https://api.groq.com/openai/v1` | Recommended starting point. Groq lists free quota and native function calling. [Free limits](https://console.groq.com/docs/rate-limits) · [Tool support](https://console.groq.com/docs/tool-use/overview) |
| Google AI Studio | `gemini-3.5-flash-lite` | `https://generativelanguage.googleapis.com/v1beta/openai` | Alternative for free-tier projects. Check the project's model availability and data terms. [Pricing and data terms](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) · [Function calling](https://aistudio.google.com/docs/openai#function-calling) |
| OpenAI | `gpt-5.4-mini` | `https://api.openai.com/v1` | Paid API alternative. [Model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) |

For Groq, sign in to the [project API keys page](https://console.groq.com/keys) and choose **Create API Key**. In the ignored local `AI_Agent/.env` file, set `AEROSCOPE_LLM_BASE_URL` and `AEROSCOPE_LLM_MODEL` to the values above, then paste the key after `AEROSCOPE_LLM_API_KEY=`. Restrict the file to the Windows account running the app, SYSTEM and administrators. Keep the key out of chat, Git, and shell history. Restart Streamlit after changing `.env`.

For local inference, a compatible HTTP endpoint must use a loopback hostname. If the endpoint ignores authentication, set a local placeholder value for `AEROSCOPE_LLM_API_KEY`.

```powershell
.\.venv\Scripts\python.exe -m streamlit run AI_Agent/app.py --server.address 127.0.0.1
```

Open the local URL Streamlit prints, normally `http://127.0.0.1:8501`. The app menu provides light and dark themes. Ask a suggested question or enter your own. Use **Inspect SQL** to see the query and bound parameters. **New conversation** resets the browser session's chat context.

## Architecture

1. Streamlit sends the question and up to six recent question-and-plan turns to the configured provider. The provider chooses one tool for analytics, schema discovery, clarification, or an unsupported request. Clear route-count and cancellation-reason requests receive a narrower analytical tool schema with one retry for an invalid plan.
2. For an analytical tool call, Python validates the metric, report, dimensions, filter values, sort and limit. The compiler builds one aggregate T-SQL query from reviewed expressions and binds filter values as parameters.
3. Schema discovery runs on request and reads metadata for the two approved analytical views. The dedicated role grants SELECT on those views and denies reads against the base tables and mutations against both views and base tables. The app checks role membership and rejects elevated connections. Queries have configurable login and statement timeouts, deterministic grouping and ordering, and a maximum of 100 displayed rows by default. One extra row detects truncation. Calendar, airline, and selected route and reason rollups use query-level memory grant caps. Route and cancellation rollups can use row mode on SQL Server 2019 and later. Cancellation queries compute an all-flights denominator only for the reason-specific cancellation rate. Delay reason queries aggregate each cause before combining the five totals.
4. Python formats the returned rows and SQL details into the answer. It discards free-form model text. Logs record operation status, durations and row counts with no prompts, credentials, result values or raw error bodies.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s AI_Agent/tests -v
$env:AEROSCOPE_LIVE_DB_TEST = 'reader'
.\.venv\Scripts\python.exe -m unittest AI_Agent.tests.test_live.LiveDatabaseTests -v
$env:AEROSCOPE_LIVE_MODEL_TEST = '1'
.\.venv\Scripts\python.exe -m unittest AI_Agent.tests.test_live.LiveProviderTests -v
```

The shared [question set](tests/questions.py) links each benchmark to a plan and the historical TSV values. The live database suite uses controlled model responses and runs an English-to-Arabic Streamlit interaction against SQL Server. When testing through an administrator on a Windows-authentication-only instance, `AEROSCOPE_LIVE_DB_TEST=impersonate` creates and uses a database-only test principal. Use `reader` to verify standalone SQL authentication. With `impersonate`, the live-provider suite can verify model behavior and SQL results through the database-only test principal while the standalone login is pending. The live provider requires its own key in both modes. The live-provider suite covers the historical benchmark, a bilingual Streamlit follow-up, unsafe and out-of-period requests, and an ambiguous KPI. Set `AEROSCOPE_LIVE_MODEL_INTERVAL` to a delay in seconds between requests if the provider's free quota requires pacing.

## Known limitations

- The tool analyzes historical 2015 data. It supports predefined KPI families and up to two grouping dimensions per query. It produces one queried answer per turn and gives a table for multi-row results.
- Question interpretation and ambiguity handling depend on the provider. Questions and recent plan context are sent to the configured endpoint. Database results and secrets stay on the host.
- Route comparisons are directional. December, January and February form the winter group within the 2015 reporting window. Month-over-month requires both adjacent months in the query scope. Airport ID 15497 is provisional in the source.
- The original Power BI file and report artifacts remain the sources for report visuals. The Phase 1 SQL tables provide the analytical subset needed for the shipped SQL and chat.
- Conversation state lasts for the active Streamlit session.

See the [implementation and verification report](VERIFICATION.md) for the status of this checkout.
