# Exploratory Data Analysis (EDA) Report

**Project:** Flight Delays and Cancellations Analysis  
**Program:** Digital Egypt Pioneers Initiative (DEPI) — Data Analysis Track  
**Dataset:** 2015 U.S. Flight Delays and Cancellations  
**Prepared by:** Ahmed Farag  
**Stage:** Phase 2 — Exploratory Data Analysis (Python)

---

## 1. Introduction

This Exploratory Data Analysis (EDA) examines U.S. domestic flight operations during 2015 to understand the dataset structure, investigate flight delay and cancellation patterns, and identify potential data quality issues before preprocessing.

The analysis was conducted using Python, primarily Pandas, Matplotlib, and Seaborn.

The main objectives are to:

- Understand the structure and characteristics of the datasets.
- Examine numerical and categorical variables.
- Investigate departure and arrival delay distributions.
- Analyze flight volumes and delay patterns across months.
- Explore airline performance and cancellation reasons.
- Identify missing values and potential duplicate records.
- Establish a foundation for the Data Quality Audit and Cleaning stages.

No records were removed or modified during this EDA stage.

## 2. Dataset Overview

The project contains three CSV datasets:

| Dataset | Records | Columns |
|---|---:|---:|
| flights.csv | 5,819,079 | 31 |
| airlines.csv | 14 | 2 |
| airports.csv | 322 | 7 |

The primary dataset, `flights.csv`, contains flight schedules, airline and airport identifiers, departure and arrival information, delay measurements, cancellation indicators, and reported delay causes.

The dataset covers January through December 2015.

The flights DataFrame uses approximately 1.4 GB of memory, making performance and memory management important considerations during preprocessing.

## 3. Data Types Inspection

The flights dataset contains 31 columns with the following data types:

| Data Type | Number of Columns |
|---|---:|
| int64 | 10 |
| float64 | 16 |
| str | 5 |

The dataset includes:

- **Numerical variables:** ARRIVAL_DELAY, DEPARTURE_DELAY, DISTANCE, AIR_TIME, and TAXI_IN.
- **Categorical variables:** AIRLINE, TAIL_NUMBER, ORIGIN_AIRPORT, DESTINATION_AIRPORT, and CANCELLATION_REASON.
- **Date components:** YEAR, MONTH, DAY, and DAY_OF_WEEK.
- **Time-related variables:** SCHEDULED_DEPARTURE, DEPARTURE_TIME, SCHEDULED_ARRIVAL, and ARRIVAL_TIME.

Although several time-related columns are stored as numerical values, they represent clock times and require appropriate conversion before time-of-day analysis.

Data type optimization may also reduce memory consumption during the cleaning stage.

## 4. Statistical Summary

Descriptive statistics were calculated for arrival and departure delays.

| Statistic | Arrival Delay | Departure Delay |
|---|---:|---:|
| Valid Records | 5,714,008 | 5,732,926 |
| Mean | 4.41 min | 9.37 min |
| Median | -5 min | -2 min |
| Standard Deviation | 39.27 min | 37.08 min |
| Minimum | -87 min | -82 min |
| 25th Percentile | -13 min | -5 min |
| 75th Percentile | 8 min | 7 min |
| Maximum | 1,971 min | 1,988 min |

### Key Findings

- Average departure delay is higher than average arrival delay.
- Both delay distributions have negative median values, indicating that more than half of the flights with recorded delays departed or arrived earlier than scheduled.
- The mean is substantially higher than the median for both measures, indicating a positively skewed distribution influenced by large delays.
- Extremely high delay values exist and require further investigation before deciding whether they should be treated as outliers.
- Negative delays are not automatically errors because they can represent early departures or arrivals.

These findings suggest that averages alone may not fully describe flight punctuality.

## 5. Categorical Data Exploration

### 5.1 Airlines

The dataset contains 14 unique airline codes, matching the number of records in the airlines reference table.

### 5.2 Airports

The flights dataset contains 628 unique origin airport identifiers, while the airports reference table contains 322 records.

This difference suggests that airport identifier formats and reference coverage require further investigation.

The highest-volume origin airports are:

| Airport | Number of Flights |
|---|---:|
| ATL | 346,836 |
| ORD | 285,884 |
| DFW | 239,551 |
| DEN | 196,055 |
| LAX | 194,673 |
| SFO | 148,008 |
| PHX | 146,815 |

ATL has the highest number of originating flights among the listed airports.

These results represent flight volume rather than punctuality or operational efficiency.

## 6. Cancellation Analysis

The dataset contains 5,819,079 flight records.

| Flight Status | Number of Flights |
|---|---:|
| Non-Cancelled | 5,729,195 |
| Cancelled | 89,884 |

The overall cancellation rate is approximately **1.54%**.

### Cancellation Reasons

| Code | Cancellation Reason | Flights |
|---|---|---:|
| A | Airline / Carrier | 25,262 |
| B | Weather | 48,851 |
| C | National Aviation System (NAS) | 15,749 |
| D | Security | 22 |

### Key Findings

- Weather is the most frequently recorded cancellation reason.
- Airline-related cancellations are the second-largest category.
- Security-related cancellations are relatively rare.
- The CANCELLATION_REASON column contains 5,729,195 missing values, corresponding to the number of non-cancelled flights.

Missing cancellation reasons are therefore structurally expected for non-cancelled flights and should not automatically be treated as data quality errors.

## 7. Monthly Flight Volume Analysis

Flight volume was analyzed across all 12 months of 2015.

| Month | Total Flights |
|---|---:|
| January | 469,968 |
| February | 429,191 |
| March | 504,312 |
| April | 485,151 |
| May | 496,993 |
| June | 503,897 |
| July | 520,718 |
| August | 510,536 |
| September | 464,946 |
| October | 486,165 |
| November | 467,972 |
| December | 479,230 |

### Key Findings

- July recorded the highest flight volume, with 520,718 flights.
- February recorded the lowest flight volume, with 429,191 flights.
- Flight activity varied throughout the year, indicating differences in monthly operational volume.
- Higher flight volume does not necessarily imply higher delay rates.

These findings support further investigation of seasonal patterns in flight performance.

## 8. Airline Arrival Delay Analysis

Average arrival delay was calculated for each airline.

Selected results are shown below:

| Airline Code | Average Arrival Delay |
|---|---:|
| NK | 14.47 min |
| F9 | 12.50 min |
| B6 | 6.68 min |
| EV | 6.59 min |
| MQ | 6.46 min |
| AA | 3.45 min |
| DL | 0.19 min |
| AS | -0.98 min |

### Key Findings

- NK recorded the highest average arrival delay among the analyzed airlines.
- F9 also showed a relatively high average arrival delay.
- AS recorded a negative average arrival delay, indicating that its flights arrived slightly early on average.
- Airline performance varies considerably across carriers.

However, average arrival delay alone is insufficient for a complete airline performance comparison.

Additional measures, including on-time arrival rates, cancellation rates, and flight volumes, should be considered in subsequent analysis.

## 9. Monthly Arrival and Departure Delay Analysis

Average arrival and departure delays were calculated for each month.

| Month | Avg. Arrival Delay (min) | Avg. Departure Delay (min) |
|---|---:|---:|
| January | 5.81 | 9.76 |
| February | 8.32 | 11.89 |
| March | 4.92 | 9.66 |
| April | 3.16 | 7.72 |
| May | 4.49 | 9.45 |
| June | 9.60 | 13.99 |
| July | 6.43 | 11.39 |
| August | 4.61 | 9.93 |
| September | -0.77 | 4.82 |
| October | -0.78 | 4.98 |
| November | 1.10 | 6.94 |
| December | 6.09 | 11.78 |

### Key Findings

- **June** recorded the highest average arrival delay (9.60 minutes) and departure delay (13.99 minutes).
- **October** recorded the lowest average arrival delay (-0.78 minutes).
- **September** recorded the lowest average departure delay (4.82 minutes).
- February and December also showed relatively high delay averages.
- Departure delays were higher than arrival delays in every month.
- Arrival and departure delays followed broadly similar monthly patterns.

The results indicate that flight delay performance varies throughout the year.

Further analysis of weather conditions, airline operations, and other reported delay causes is necessary before attributing these variations to specific factors.

## 10. Duplicate Records Analysis

Duplicate records were investigated using two methods.

### 10.1 Full Duplicate Check

All 31 columns were compared to identify completely identical records.

**Result: 0 fully duplicated records.**

No exact duplicate rows were found in the dataset.

### 10.2 Potential Flight-Level Duplicates

A second check was performed using the following flight identifiers:

- YEAR
- MONTH
- DAY
- AIRLINE
- FLIGHT_NUMBER
- ORIGIN_AIRPORT
- SCHEDULED_DEPARTURE

**Result: 1 potentially duplicated record**, corresponding to two rows sharing the selected identifiers.

The records share the following information:

| Field | Value |
|---|---|
| Date | August 29, 2015 |
| Airline | AA |
| Flight Number | 803 |
| Origin Airport | STT |
| Scheduled Departure | 14:35 |
| Cancellation Status | Cancelled |

However, the destination airports differ:

- First record: CLT
- Second record: SJU

Both records were cancelled with cancellation reason A (Airline / Carrier).

### Interpretation

Although the records share several flight identifiers, their different destination airports mean they are not identical records.

This case requires further investigation before determining whether it represents a data issue or separate operational records.

No records were removed during this stage.

## 11. Initial Data Quality Assessment

The initial EDA identified missing values in several operational columns.

| Column | Missing Values |
|---|---:|
| TAIL_NUMBER | 14,721 |
| DEPARTURE_TIME | 86,153 |
| DEPARTURE_DELAY | 86,153 |
| TAXI_OUT | 89,047 |
| WHEELS_OFF | 89,047 |
| SCHEDULED_TIME | 6 |
| ELAPSED_TIME | 105,071 |
| AIR_TIME | 105,071 |
| WHEELS_ON | 92,513 |
| TAXI_IN | 92,513 |
| ARRIVAL_TIME | 92,513 |
| ARRIVAL_DELAY | 105,071 |
| CANCELLATION_REASON | 5,729,195 |

The five delay-cause columns each contain 4,755,640 missing values:

- AIR_SYSTEM_DELAY
- SECURITY_DELAY
- AIRLINE_DELAY
- LATE_AIRCRAFT_DELAY
- WEATHER_DELAY

### Issues Requiring Further Investigation

1. Determine whether missing operational values are associated with cancelled or diverted flights.
2. Distinguish structurally expected missing values from genuine data quality problems.
3. Validate airport identifiers against the airports reference table.
4. Investigate the potential flight-level duplicate identified during the EDA.
5. Examine extreme delay values without automatically removing valid observations.
6. Validate time-related fields before conversion.
7. Establish consistent eligibility rules for calculating delay KPIs.

No missing values were replaced and no rows were deleted during this stage.

## 12. Visual Exploration

The following visualizations were generated during the EDA:

**Arrival Delay Distribution:** A histogram was used to examine the distribution of arrival delays. An additional histogram focused on the range from -60 to 180 minutes to improve visibility without modifying the underlying dataset.

**Monthly Flight Volume:** A bar chart was used to compare the number of scheduled flight records across the 12 months.

**Monthly Delay Comparison:** A line chart compared average arrival and departure delays by month, highlighting the relatively high delay averages in June and lower averages in September and October.

**Cancellation Distribution:** A bar chart compared cancelled and non-cancelled flight counts, illustrating the substantially smaller number of cancelled flights.

These visualizations complement the descriptive statistics and support the identification of patterns requiring further investigation.

## 13. Conclusion and Next Steps

The EDA provided an initial understanding of the 2015 U.S. flight dataset and identified several important findings:

- The dataset contains more than 5.8 million flight records.
- Departure delays are higher than arrival delays on average.
- Delay distributions are positively skewed, with some extreme values.
- Approximately 1.54% of flight records are cancelled.
- Weather is the most frequently recorded cancellation reason.
- July has the highest flight volume, while June has the highest average arrival and departure delays.
- No fully duplicated records were identified.
- One potential flight-level duplicate requires further validation.
- Missing operational values and airport identifier consistency require additional investigation.

The next project stage is **Data Quality Audit**, followed by Data Cleaning and Preprocessing.

This stage will focus on validating missing values, investigating exceptional records, standardizing data types and airport codes, and preparing a reliable dataset for SQL Server and Power BI.

All preprocessing decisions will be documented to ensure transparency, reproducibility, and consistent KPI calculations across the project.