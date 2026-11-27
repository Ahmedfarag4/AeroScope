# Task 05 — Exploratory Data Analysis Report

## Dataset

The analysis uses the cleaned 2015 flight dataset containing **5,819,079 flights**.

| Flight status | Flights | Percentage |
|---|---:|---:|
| Completed | 5,714,008 | 98.19% |
| Cancelled | 89,884 | 1.54% |
| Diverted | 15,187 | 0.26% |

## Key Findings

### Arrival delays

**18.61%** of completed flights were delayed on arrival by at least 15 minutes. June had the highest monthly rate (**23.48%**), closely followed by February (**23.35%**). October had the lowest rate (**12.44%**).

### Airlines

Spirit Air Lines had the highest percentage of completed flights arriving at least 15 minutes late (**29.71%**), followed by Frontier Airlines (**26.16%**). Hawaiian Airlines had the lowest rate (**11.33%**). These are percentages, not total counts of delayed flights.

### Cancellations

The overall cancellation rate was **1.54%**. February recorded the highest monthly cancellation rate (**4.78%**), while September had the lowest (**0.45%**).

### Busiest departure airports

Atlanta (ATL) recorded the highest number of departures (**379,424**), followed by Chicago O'Hare (ORD, **313,536**) and Dallas/Fort Worth (DFW, **260,595**).

## Conclusion

Arrival delays and cancellations varied across months and airlines. June had the highest share of completed flights arriving at least 15 minutes late, while February had the highest cancellation rate. ATL was the busiest origin airport in the dataset.

## Notes

- Arrival delay rates include **completed flights only** and use the 15-minute threshold.
- Cancellation rates use **all scheduled flight records**.
- Airport counts exclude rows marked for provisional airport mapping review; the earlier Task 04 report identified 28 such rows.
- Findings are descriptive and do not establish causes of delays or cancellations.

**Source:** `notebooks/04_exploratory_data_analysis.ipynb` (saved outputs).
