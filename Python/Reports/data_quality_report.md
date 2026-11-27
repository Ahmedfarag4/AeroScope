# Data Quality Audit Report
## Flight Delays and Cancellations Analysis — 2015

**Project:** Flight Delays and Cancellations Analysis  
**Dataset:** 2015 U.S. Domestic Flights  
**Phase:** Python — Data Quality Audit  
**Status:** Audit Completed; Cleaning Pending  
**Tools:** Python, Pandas, Jupyter Notebook

---

## 1. Executive Summary

This report documents the data quality assessment conducted on the 2015 U.S. domestic flights dataset.

The audit evaluated missing values, duplicate records, flight status consistency, cancellation reasons, delay information, airport identifiers, numerical validity, and extreme delay observations.

The dataset contains **5,819,079 flight records and 31 columns**.

Overall, the dataset demonstrates strong consistency across several important operational fields. Most missing values are associated with flight cancellation, diversion, or delay reporting rules rather than unexplained data loss.

However, the audit identified several issues requiring attention during the cleaning and preparation stages, particularly inconsistent airport identifiers during October 2015, one potential duplicate case, and a small number of extreme delay observations.

No source records were modified or deleted during this audit.

## 2. Dataset Overview

| Dataset | Records | Columns |
|---|---:|---:|
| Flights | 5,819,079 | 31 |
| Airlines | 14 | 2 |
| Airports | 322 | 7 |

The flights dataset contains scheduling information, airline and airport identifiers, flight status indicators, operational timestamps, delay measurements, and cancellation details.

The airlines and airports datasets provide reference information for subsequent data integration and reporting.

## 3. Missing Values Assessment

Missing values were examined to determine whether they represent actual data quality problems or expected conditions associated with flight operations.

### 3.1 Missing Values Summary

| Column or Group | Missing Values |
|---|---:|
| CANCELLATION_REASON | 5,729,195 |
| AIR_SYSTEM_DELAY | 4,755,640 |
| SECURITY_DELAY | 4,755,640 |
| AIRLINE_DELAY | 4,755,640 |
| LATE_AIRCRAFT_DELAY | 4,755,640 |
| WEATHER_DELAY | 4,755,640 |
| ARRIVAL_DELAY | 105,071 |
| AIR_TIME | 105,071 |
| ELAPSED_TIME | 105,071 |
| ARRIVAL_TIME | 92,513 |
| WHEELS_ON | 92,513 |
| TAXI_IN | 92,513 |
| WHEELS_OFF | 89,047 |
| TAXI_OUT | 89,047 |
| DEPARTURE_TIME | 86,153 |
| DEPARTURE_DELAY | 86,153 |
| TAIL_NUMBER | 14,721 |
| SCHEDULED_TIME | 6 |

Several key fields, including flight date, airline, flight number, origin airport, destination airport, distance, cancellation status, and diversion status, contain no missing values.

### 3.2 Arrival Delay Missing Values

A total of **105,071 records** have missing `ARRIVAL_DELAY` values.

The breakdown is:

| Flight Status | Records |
|---|---:|
| Cancelled | 89,884 |
| Diverted | 15,187 |
| Total | 105,071 |

All missing arrival delay values belong to cancelled or diverted flights.

No normally completed flight was found to have a missing arrival delay value.

**Assessment:** These missing values are consistent with flight status and should not be replaced with zero.

### 3.3 Departure Delay Missing Values

A total of **86,153 records** have missing `DEPARTURE_DELAY` values.

All these records are cancelled flights.

However, the dataset contains 89,884 cancelled flights, meaning **3,731 cancelled flights have a recorded departure delay**.

A sample inspection confirmed that some cancelled flights also contain recorded departure times and delay measurements.

This does not necessarily establish that these flights completed a departure operation.

**Assessment:** Preserve the original records and exclude cancelled flights from completed-flight delay KPIs.

### 3.4 Cancellation Reason Missing Values

The `CANCELLATION_REASON` field contains 5,729,195 missing values.

Validation confirmed that:

- All 89,884 cancelled flights have a recorded cancellation reason.
- All 5,729,195 non-cancelled flights have no recorded cancellation reason.
- No inconsistencies were detected between cancellation status and reason availability.

**Assessment:** Missing cancellation reasons are structurally expected for non-cancelled flights.

### 3.5 Delay Cause Missing Values

Five columns describe reported delay causes:

- `AIR_SYSTEM_DELAY`
- `SECURITY_DELAY`
- `AIRLINE_DELAY`
- `LATE_AIRCRAFT_DELAY`
- `WEATHER_DELAY`

Each contains 4,755,640 missing values.

The analysis showed a clear relationship between the availability of delay cause information and arrival delay duration.

| Condition | Valid Arrival Delay Records | Minimum Delay | Maximum Delay |
|---|---:|---:|---:|
| No delay cause recorded | 4,650,569 | −87 minutes | 14 minutes |
| At least one delay cause recorded | 1,063,439 | 15 minutes | 1,971 minutes |

The observed reporting boundary is **15 minutes of arrival delay**.

This aligns with the project's delayed-flight classification rule:

`ARRIVAL_DELAY >= 15`

**Assessment:** Missing delay cause information should not be automatically interpreted as zero-minute contributions. The missingness reflects the delay reporting structure.

### 3.6 Tail Number Missing Values

The `TAIL_NUMBER` column contains **14,721 missing values**.

All affected records belong to cancelled flights.

No non-cancelled flights were found with missing tail numbers.

**Assessment:** Retain these records without generating artificial aircraft identifiers.

### 3.7 Scheduled Time Missing Values

Only **6 records** have missing `SCHEDULED_TIME` values.

The investigation found:

| Flight Status | Records |
|---|---:|
| Cancelled | 5 |
| Diverted | 1 |
| Completed | 0 |

All six records belong to airline `NK`.

**Assessment:** Preserve these records and their missing values. No completed flights are affected.

## 4. Duplicate Records Assessment

Two duplicate checks were considered.

### 4.1 Exact Duplicates

**Exact duplicate rows: 0**

No completely identical flight records were detected.

### 4.2 Potential Duplicate Flight Identifiers

A flight identification check using date, airline, flight number, origin airport, and scheduled departure identified one potential duplicate occurrence involving two records.

| Attribute | Record 1 | Record 2 |
|---|---|---|
| Date | 2015-08-29 | 2015-08-29 |
| Airline | AA | AA |
| Flight Number | 803 | 803 |
| Origin Airport | STT | STT |
| Destination Airport | CLT | SJU |
| Scheduled Departure | 1435 | 1435 |
| Cancelled | Yes | Yes |
| Cancellation Reason | A | A |

The two records have different destination airports.

Therefore, they cannot be classified as exact duplicates.

**Assessment:** Retain both records pending further verification. Automatic removal could incorrectly eliminate a legitimate record.

## 5. Airport Identifier Consistency

Airport identifier consistency represents the most significant integration issue identified during the audit.

### 5.1 Reference Matching Results

| Field | Records Without Reference Match |
|---|---:|
| ORIGIN_AIRPORT | 486,165 |
| DESTINATION_AIRPORT | 486,165 |

Each field has unmatched airport identifiers in approximately **8.35%** of flight records.

### 5.2 Monthly Investigation

A monthly investigation of origin airport mismatches produced the following results:

| Period | Unmatched Origin Records |
|---|---:|
| January–September | 0 |
| October | 486,165 |
| November–December | 0 |

All origin airport mismatches are concentrated in October 2015.

The affected month contains 486,165 flights, meaning every October record has an origin airport identifier that does not match the IATA reference list.

### 5.3 Identifier Format Investigation

Sample airport identifiers showed:

- January–September: alphabetic airport codes, such as `ANC`, `LAX`, and `LAS`.
- October: numeric identifiers, such as `14747`.
- November–December: alphabetic airport codes, such as `LAS` and `SEA`.

The results indicate an airport identifier format inconsistency during October 2015.

**Assessment:** A direct join between the flight airport columns and `airports.IATA_CODE` would fail for October records.

**Required action:** Obtain and validate an authoritative mapping between the numeric airport identifiers and their corresponding airport codes before completing airport reference integration.

October records must not be deleted or mapped through unsupported assumptions.

## 6. Numerical Data Validation

### 6.1 Flight Distance

The `DISTANCE` field was examined for missing, zero, and negative values.

| Statistic | Value |
|---|---:|
| Valid Records | 5,819,079 |
| Mean | 822.36 miles |
| Median | 647 miles |
| Minimum | 21 miles |
| Maximum | 4,983 miles |
| Zero or Negative Values | 0 |

No missing, zero, or negative distances were identified.

**Assessment:** The distance field passed the basic numerical validity checks.

### 6.2 Flight Duration Fields

Three duration fields were assessed.

| Field | Minimum | Maximum | Zero or Negative Values |
|---|---:|---:|---:|
| SCHEDULED_TIME | 18 minutes | 718 minutes | 0 |
| ELAPSED_TIME | 14 minutes | 766 minutes | 0 |
| AIR_TIME | 7 minutes | 690 minutes | 0 |

All non-missing recorded durations are positive.

**Assessment:** No invalid non-positive durations were detected.

## 7. Flight Time Consistency

The following operational relationship was tested:

`ELAPSED_TIME = AIR_TIME + TAXI_OUT + TAXI_IN`

For all **5,714,008 records** with the required values available, the calculated difference was exactly zero.

**Assessment:** The flight duration components are internally consistent across all evaluated records.

No corrective action is required based on this check.

## 8. Flight Status Validation

The `CANCELLED` and `DIVERTED` columns were examined for invalid values and contradictory status combinations.

Both columns contain only the expected binary values, `0` and `1`.

### 8.1 Status Distribution

| Status | Records |
|---|---:|
| Completed | 5,714,008 |
| Cancelled | 89,884 |
| Diverted | 15,187 |
| Total | 5,819,079 |

No record was simultaneously marked as cancelled and diverted.

The three status categories account for the entire dataset.

**Assessment:** Flight status indicators are complete, mutually consistent, and suitable for defining KPI populations.

## 9. Extreme Delay Assessment

Arrival and departure delay measurements were inspected for unusually large values.

### 9.1 Delay Statistics

| Statistic | Arrival Delay | Departure Delay |
|---|---:|---:|
| Mean | 4.41 minutes | 9.37 minutes |
| Median | −5 minutes | −2 minutes |
| Minimum | −87 minutes | −82 minutes |
| Maximum | 1,971 minutes | 1,988 minutes |

Negative delay values represent early arrival or departure and are not automatically invalid.

### 9.2 Delays Exceeding 24 Hours

A threshold of 1,440 minutes was used to identify extreme observations.

| Condition | Records |
|---|---:|
| Arrival Delay > 1,440 minutes | 32 |
| Departure Delay > 1,440 minutes | 32 |
| Unique Records Meeting Either Condition | 33 |
| Records Meeting Both Conditions | 31 |

The investigation identified **33 unique extreme-delay records**.

A sample inspection showed completed flights with large and generally comparable departure and arrival delays.

For example, airline `AA`, flight `1322`, on January 23 recorded:

- Departure delay: 1,988 minutes
- Arrival delay: 1,971 minutes
- Cancelled: No
- Diverted: No

These observations are unusual but cannot be classified as errors without additional supporting evidence.

**Assessment:** Retain the extreme values and document them for further review. Do not automatically remove or cap them.

## 10. Data Quality Findings and Recommended Actions

| Finding | Assessment | Recommended Action |
|---|---|---|
| Missing arrival delays | Explained by cancelled/diverted status | Preserve missing values; use eligible flights for KPIs |
| Missing departure delays | Associated with cancelled flights | Preserve values; exclude cancellations from completed-flight delay KPIs |
| Missing cancellation reasons | Structurally expected | Preserve null values |
| Missing delay causes | Consistent with 15-minute reporting boundary | Preserve nulls and document interpretation |
| Missing tail numbers | Restricted to cancelled flights | Preserve nulls |
| Missing scheduled times | Six cancelled/diverted records | Preserve and document |
| Exact duplicates | None detected | No removal |
| Potential duplicate | One pair with different destinations | Retain pending verification |
| Airport identifier mismatch | All October flights affected | Resolve using authoritative mapping |
| Invalid distances | None detected | No correction required |
| Invalid non-positive durations | None detected | No correction required |
| Flight duration inconsistency | None detected | No correction required |
| Invalid flight status combinations | None detected | No correction required |
| Extreme delays | 33 unique records | Retain and review |

## 11. Implications for KPI Calculations

The audit established several important requirements for downstream analysis.

### 11.1 Completed-Flight Delay Metrics

Arrival delay metrics should use eligible completed flights with valid arrival delay measurements.

Cancelled and diverted flights must be handled separately.

Departure delay calculations should follow the agreed KPI eligibility rules rather than relying on non-null values alone.

### 11.2 On-Time Performance

For eligible completed flights:

- **On-time:** `ARRIVAL_DELAY < 15`
- **Delayed:** `ARRIVAL_DELAY >= 15`

Negative arrival delay values are valid and belong to the on-time category.

### 11.3 Cancellation Rate

Cancellation rate should be calculated as:

`Cancelled Flights / Total Scheduled Flights × 100`

When comparing airlines, cancellation rates should be used rather than cancellation counts alone, since airlines operate different numbers of flights.

### 11.4 Airport-Level Analysis

Airport-level reporting requires resolving October's numeric airport identifiers before reference-table integration.

Until the mapping is validated, airport-based aggregations and joins may produce incomplete or misleading results.

### 11.5 Extreme Delay Observations

Extreme delays should remain in the dataset unless further investigation establishes that they are incorrect.

Their potential effect on averages should be considered when interpreting delay performance.

## 12. Next Steps

The following actions are planned for the subsequent preparation stages:

1. Create a separate working copy of the source data while preserving the original CSV files.
2. Apply documented missing-value handling rules based on flight status and field meaning.
3. Preserve valid negative delay measurements.
4. Review extreme observations without automatic deletion or capping.
5. Investigate and validate the October airport identifier mapping.
6. Standardize data types and operational time representations.
7. Create analysis-ready fields for flight status, on-time performance, and reporting.
8. Validate cleaned data and approved KPIs before SQL Server export.

## 13. Conclusion

The Data Quality Audit identified a dataset with generally consistent operational measurements and flight status information.

Most missing values have clear relationships with cancellation, diversion, or delay reporting conditions and should not be treated as ordinary missing-data errors.

No exact duplicate records, invalid flight status combinations, non-positive flight durations, or flight time arithmetic inconsistencies were detected.

The principal unresolved issue is the airport identifier format inconsistency affecting all October 2015 flights. One potential duplicate case and 33 extreme-delay records also remain documented for further review.

**The audit phase is complete. The dataset is ready to proceed to controlled cleaning and preparation, but it should not yet be considered fully standardized or ready for final airport-level reporting.**

---

**Audit Status:** Completed  
**Data Cleaning Status:** Not Started  
**Original Data Modified:** No