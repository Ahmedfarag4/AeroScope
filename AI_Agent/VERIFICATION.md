# Phase 1 implementation and verification

Phase 1 end-to-end verification and the GitHub checkpoint were run on 2026-12-10 (Africa/Cairo). The work is on the `feature/ai-agent-phase1` branch.

## Implementation

| Files | Delivered |
| --- | --- |
| `setup_db.py` | Transactional SQL Server bulk import, validated lookups, columnstore index, analytical views, and reader role |
| `analytics.py` | Validated T-SQL compiler with supported KPIs, dimensions, filters, ranking, reason composition, and month-over-month metrics |
| `provider.py`, `agent.py` | Configurable native tool calling, English and Arabic requests, bounded conversation context, and result-backed responses |
| `database.py`, `config.py`, `.env.example` | ODBC integration, schema discovery, permission checks, row limits, timeouts, and structured logs |
| `app.py`, `../.streamlit/config.toml` | Historical chat, light and dark themes, suggestions, tables, SQL inspection, and reset |
| `tests/` | Unit tests, 33 historical question cases, independent SQL checks, Streamlit interaction tests, and an optional live-provider benchmark |

## Environment and data

- Python 3.14.6, Microsoft ODBC Driver 18, and SQL Server Express on the local machine. The import used Windows authentication over shared memory. The final application checks used the separate database-scoped reader over the same local transport.
- The Kaggle archive supplied the three raw CSVs. The project archive supplied the original analysis-ready export, the 14-airline and 322-airport lookup files, and the October airport mapping. ZIP checksums passed on the extracted inputs. The Phase 1 import consumed the original prepared export.
- The initial import rolled back after SQL Server rejected a lookup constraint. The corrected import defined lookup codes as non-null at table creation and committed all rows and views in `Depi_Flights`. The original data-preparation notebooks and Power BI refresh were outside the executed verification.

## Database validation

The repository's existing overall, departure, and airport validation SQL ran directly against the imported SQL Server database.

| Metric | Observed |
| --- | ---: |
| Total flights | 5,819,079 |
| Eligible arrivals | 5,714,008 |
| On-time arrivals | 4,650,569 |
| Delayed arrivals | 1,063,439 |
| On-time arrival rate | 81.39% |
| Arrival delay rate | 18.61% |
| Cancelled flights | 89,884 |
| Cancellation rate | 1.54% |
| Diverted flights | 15,187 |
| Departure delay rate | 18.38% |
| Arrival delays of 60 minutes or more | 325,591 |
| Arrival delays of 120 minutes or more | 116,256 |
| Unique airport codes | 322 |
| Unmatched airport codes | 0 |
| Airport rows with invalid or missing coordinates | 3 |

The original airport mapping still marks ID 15497 as provisional. The three coordinate exceptions were reproduced from the historical validation.

## Standalone SQL reader

SQL Express originally rejected SQL-password authentication in its Windows-only mode, even after the database-scoped reader was created. With approval, the SQL Express instance was switched to mixed authentication and restarted. `Depi_Flights` uses partial containment. The application connects as the database-scoped `aeroscope_agent`, whose application permissions come from `aeroscope_reader`.

- A fresh ODBC connection authenticated as `aeroscope_agent` in `Depi_Flights` and discovered both approved analytical views.
- Both views allowed SELECT. SQL Server denied base-table reads, a no-op DELETE on the flight view, and a connection to a separate local user database. The reader had zero effective view write and alter permissions and zero CREATE TABLE or ALTER ANY USER permissions.
- The built-in `sa` login was disabled after restart, and SQL Server reported zero T-SQL TCP listeners. The application connects over local shared memory.
- A failed connection produced an error response without data. A forced statement timed out, and a limited route query returned the requested row count with a truncation indicator.
- The database password and API key are held in the ignored local `.env` file, which has a protected Windows access-control list.

## Live provider and accuracy

Groq `openai/gpt-oss-120b` authenticated successfully and used native function calling. The original historical benchmark had 31 of 33 passing cases through Groq and live SQL Server under the test principal. The two revised cases passed through the standalone reader. All 33 SQL cases also passed in one standalone-reader run with controlled plans. Three extra cases compared route ranking, monthly volume change, and cancellation-reason denominators with independent SQL.

- The provider client now identifies itself as AeroScopeAI. The default Python client identification had returned HTTP 403 before authentication. The app reports authentication, access, and rate-limit errors separately.
- The live provider rejected a tool schema that required a defaulted report field. The declared tool schema now agrees with the compiler's optional fields.
- An explicit current-period question initially generated an unnecessary clarification. The app now declines unambiguous current-period requests in English and Arabic before calling the provider or the database, while retaining historical time-of-day questions.
- The airline comparison test originally required row order that the prompt did not specify. It now compares unordered groups by identifier and specifies the requested rate. The per-airline mean-delay question now explicitly requests one row per IATA code.
- The final local suite passed 22 unit and live-database tests. Its four separately enabled live-provider tests passed in the targeted run, which included the two revised benchmark cases, a bilingual Streamlit chat, ambiguous KPI clarification, and unsafe and current-period requests.

[Groq tool support](https://console.groq.com/docs/tool-use/overview) · [Groq free-tier limits](https://console.groq.com/docs/rate-limits) · [SQL Server authentication modes](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/change-server-authentication-mode)

## Browser verification

Streamlit is running at `http://127.0.0.1:8501`. In the running app, the English question about all 2015 flights returned **5,819,079**. The follow-up **وماذا عن شهر فبراير فقط؟** returned **429,191** in Arabic without repeating the metric. Both turns displayed tables, and **Inspect SQL** showed the February values bound separately from the query text. Earlier UI checks also covered the light and dark palettes, a 390-pixel viewport, suggested questions, and conversation reset.

## GitHub checkpoint review

- The lowest arrival-delay route ranking originally listed routes with no eligible arrivals before routes with measured rates. Ascending KPI rankings now place missing values after measured values. The regression matched independent SQL that filters out unmeasured routes, and an ascending month-over-month query also placed the undefined January value after measured months.
- All six original SQL analysis scripts ran successfully against the local database. The original Data, Python, SQL, Power BI, and Documentation paths match the pre-Phase-1 commit. The preserved Power BI report contains an embedded Power BI model, and the tracked reference CSVs and result TSVs support historical reproduction.
- The repository audit checked credential values and recognizable token patterns, tracked paths, checkpoint candidate paths, and sensitive path names in Git history. The local credentials, virtual environment, logs, raw and prepared flight files, and airport-mapping input are Git-ignored.
- The dark-theme executive and light-theme Arabic comparison screenshots were captured from the running app. The two JPEG files are 1280 by 720 and show only aggregate historical results. [Executive screenshot](screenshots/executive-overview.jpg) · [Arabic comparison screenshot](screenshots/arabic-airline-comparison.jpg)

### Complete checkpoint benchmark

The single post-fix run used live Groq `openai/gpt-oss-120b`, the standalone database-scoped `aeroscope_agent` login, and all 33 historical questions in the [benchmark](tests/questions.py). It matched **28/33 questions (84.8%)**, with five failed cases. Counts and identifiers were compared exactly. Decimal measures were checked to the precision of the reference outputs. The other 25 test methods passed, including the read-only permissions, separate SQL checks, bilingual chat, ambiguity, and unsafe request tests.

| Question | Observed failure |
| --- | --- |
| How many directional routes were served? | The returned total was 1. Independent SQL returned 4,698. |
| Show monthly volume and arrival delay rates. | SQL Server returned timeout state `HYT00`. An independent reader query subsequently returned the 12 monthly rows. |
| Which was the busiest month? | SQL Server returned timeout state `HYT00`. |
| Compare AA and DL by on-time arrival rate. | SQL Server returned timeout state `HYT00`. |
| List all cancellation reason counts. | The provider selected schema discovery and returned column metadata. |

The corrected ascending route ranking was also verified in the running browser after restarting Streamlit. The three displayed routes had measured rates. The complete-run failures above are recorded as remaining model interpretation and SQL latency issues.

On a separate diagnostic replay, four of the five failed cases matched, including the directional-route total and all three timed-out requests. Cancellation reason counts still failed because the model returned an invalid plan. The controlled SQL test passed for the same cancellation query. The full checkpoint score remains 28/33.


## Final reliability verification

The complete post-fix run matched **33/33 questions (100%)** with live Groq `openai/gpt-oss-120b` and the dedicated database-scoped `aeroscope_agent` reader. It used the same 33 prompts and reference answers as the GitHub checkpoint. There were no failed benchmark cases.

| End-to-end response time | Seconds |
| --- | ---: |
| Median | 1.061 |
| 95th percentile | 3.389 |
| Maximum | 3.711 |

These timings measure the provider and application query path. They exclude the deliberate delay between API requests for quota pacing.

| Previously failed case | Result | Response time |
| --- | --- | ---: |
| How many directional routes were served? | Matched reference | 3.389 s |
| Show monthly volume and arrival delay rates. | Matched reference | 1.477 s |
| Which was the busiest month? | Matched reference | 1.530 s |
| Compare AA and DL by on-time arrival rate. | Matched reference | 3.711 s |
| List all cancellation reason counts. | Matched reference | 1.023 s |

### Root causes and fixes

- The directional-route count had returned a count within a route instead of the total number of distinct origin–destination pairs. The planner now gives clear route-count requests a narrower analytical tool description. Validation removes redundant route grouping for a distinct-route total while preserving filters and useful breakdowns such as per-airline counts.
- Cancellation-reason requests had selected schema discovery or proposed an incompatible plan. Clear reason requests now get the cancellation report schema, and validation handles the report's implicit reason grouping. A rejected or invalid scoped call can be retried once. Explicit metadata requests still use the schema tool. Cancellation count queries only calculate the all-flights denominator when the selected rate requires it.
- Query Store captured the monthly KPI and busiest-month queries spending nearly all 25 seconds in the Memory wait category. Their plans requested roughly 69,320 KiB despite using 1,680 KiB in controlled execution. The airline comparison requested 69,328 KiB and used 1,624 KiB. Its aborted execution was unavailable in Query Store, so the grant evidence establishes a similar risk without proving its exact timeout cause.
- The compiler caps the memory grant for tightly bounded calendar and airline groupings. In actual execution plans for all three queries, the grant fell to 3,408 KiB, about 95% below the original grants, with the same KPI outputs. Normal analytical queries also skip the separate metadata discovery call. The SQL statement timeout remains 25 seconds. The approved views, bound parameters, and SQL role checks still govern execution. [SQL Server memory grant diagnostics](https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/performance/troubleshoot-memory-grant-issues)

- During the supporting SQL checks, Query Store captured two route ranking queries spending 24.70–24.99 seconds waiting for memory. Both requested more than 70,000 KiB. With a capped row-mode plan, the controlled route queries requested 1,024–1,040 KiB and completed in 4.46–6.15 seconds under the observed local load. Cancellation reports now aggregate the all-flight denominator separately when needed. Delay reason reports reduce the flights to per-cause totals before expanding the five reasons. Independent SQL checks confirmed the affected rollups, including filtered denominators, delay counts and minutes, and ascending rankings.

### Supporting checks

- The 23 unit tests passed, including route-count grouping, cancellation tool selection and retry, parameter binding, and SQL Server 2017 hint compatibility.
- Dedicated-reader SQL regressions checked the five earlier failures against the historical reference. The controlled route count, cancellation count, and delay reason ranking also passed against their historical references. Independent SQL confirmed route rankings, cancellation and delay denominators, and delay totals and averages. The forced-timeout and row-limit tests passed.
- The live permission check confirmed the dedicated login can read the approved views and is denied base-table access and mutation. The original checkpoint also verified that the reader could not connect to another user database. The bilingual follow-up, clarification, and unsafe-request checks passed during the reliability work.

The benchmark covers the defined 2015 historical question set on local SQL Server Express. Provider output, quota limits, and database contention can affect other requests. Live verification used SQL Server major version 17.
