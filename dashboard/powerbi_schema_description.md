# PowerBI Dashboard — Schema and Design Specification
# GPU Performance Analytics System

---

## Data Source Configuration

**Connection type:** Import from SQLite (via ODBC connector or exported CSV files)

**Source tables:**
- `fact_gpu_performance`
- `dim_gpu`
- `dim_workload`
- `dim_time`
- `dim_location`

**Relationships (all single-direction, many-to-one from fact):**
- `fact_gpu_performance[gpu_key]` → `dim_gpu[gpu_key]`
- `fact_gpu_performance[workload_key]` → `dim_workload[workload_key]`
- `fact_gpu_performance[time_key]` → `dim_time[time_key]`
- `fact_gpu_performance[location_key]` → `dim_location[location_key]`

---

## DAX Measures

```dax
Avg GPU Utilization =
    AVERAGE(fact_gpu_performance[gpu_utilization_raw])

Avg Performance Score =
    AVERAGE(fact_gpu_performance[performance_score])

Total Errors =
    SUM(fact_gpu_performance[error_count])

Avg Temperature C =
    AVERAGE(fact_gpu_performance[temperature])

Avg Power Usage W =
    AVERAGE(fact_gpu_performance[power_usage])

Avg Power Efficiency =
    AVERAGE(fact_gpu_performance[power_efficiency])

Avg Thermal Efficiency =
    AVERAGE(fact_gpu_performance[thermal_efficiency])

Avg Failure Rate =
    AVERAGE(fact_gpu_performance[failure_rate])

GPU Count =
    DISTINCTCOUNT(dim_gpu[gpu_id])

High Risk GPU Count =
    CALCULATE(
        DISTINCTCOUNT(fact_gpu_performance[gpu_key]),
        FILTER(
            fact_gpu_performance,
            fact_gpu_performance[failure_rate] > 0.05
        )
    )

MoM Error Change % =
    VAR CurrentMonth = [Total Errors]
    VAR PriorMonth =
        CALCULATE(
            [Total Errors],
            DATEADD(dim_time[timestamp], -1, MONTH)
        )
    RETURN
        DIVIDE(CurrentMonth - PriorMonth, PriorMonth, 0)

Performance Score Below Threshold =
    CALCULATE(
        COUNTROWS(fact_gpu_performance),
        fact_gpu_performance[performance_score] < 0.40
    )

Error Rate per 1000 Records =
    DIVIDE([Total Errors], COUNTROWS(fact_gpu_performance), 0) * 1000
```

---

## Page 1: Executive Overview

**Purpose:** Provide leadership with a one-glance summary of fleet health and performance.

**KPI Cards (top row):**
| KPI | Measure | Format |
|-----|---------|--------|
| Total GPUs | `GPU Count` | Integer |
| Fleet Avg Performance Score | `Avg Performance Score` | 2 decimal |
| Fleet Avg GPU Utilization | `Avg GPU Utilization` | % |
| Total Errors (period) | `Total Errors` | Integer, comma-formatted |
| High Risk GPUs | `High Risk GPU Count` | Integer, red if > 10 |

**Visuals:**
1. **Line chart** — `Avg GPU Utilization` and `Avg Performance Score` over `dim_time[month]` (dual Y-axis)
2. **Clustered bar chart** — `Avg Performance Score` by `dim_gpu[architecture]`
3. **Map visual** — `Avg GPU Utilization` by `dim_location[data_center_location]` (bubble size = GPU Count)
4. **Donut chart** — Record distribution by `dim_workload[workload_type]`

**Filters (page-level slicers):**
- `dim_time[year]` — single select
- `dim_time[month]` — multi-select
- `dim_location[data_center_location]` — multi-select

**Drill-down logic:**
- Bar chart drills from architecture → gpu_id
- Line chart drills from year → month → day → hour

---

## Page 2: GPU Health Monitoring

**Purpose:** Track real-time-style health indicators per GPU and data center.

**KPI Cards:**
| KPI | Alert condition |
|-----|----------------|
| Avg Temperature C | Red if > 85 |
| Avg Failure Rate | Red if > 0.05 |
| Error Rate per 1000 Records | Conditional formatting |
| High Risk GPU Count | Red if > 0 |

**Visuals:**
1. **Matrix table** — Rows: `dim_gpu[gpu_id]`, Columns: `dim_workload[workload_type]`, Values: `Avg Performance Score` with heatmap conditional formatting
2. **Scatter chart** — X: `Avg Temperature C`, Y: `Avg GPU Utilization`, bubble size: `Total Errors`, color: `architecture`
3. **Bar chart** — `Total Errors` by `dim_location[data_center_location]`
4. **Line chart** — `Avg Temperature C` over time (hourly granularity)

**Filters:**
- `dim_gpu[architecture]` — multi-select
- `dim_location[data_center_location]` — multi-select
- Date range picker on `dim_time[timestamp]`

**Drill-down logic:**
- Matrix drills from architecture → gpu_id → job_id
- Location bar chart cross-filters scatter chart

---

## Page 3: Performance Benchmark

**Purpose:** Compare GPU architectures and workload types across efficiency KPIs.

**KPI Cards:**
| KPI |
|-----|
| Avg Power Efficiency |
| Avg Thermal Efficiency |
| Avg Performance Score (filtered) |
| Performance Score Below Threshold count |

**Visuals:**
1. **Clustered column chart** — `Avg Performance Score` by architecture, grouped by workload type
2. **Heatmap (matrix)** — Architecture (rows) × Workload (columns), value: `Avg Power Efficiency` with color scale
3. **100% stacked bar** — `Total Errors` distribution by architecture
4. **Line chart** — `Avg Power Usage W` over `dim_time[month]` by architecture
5. **Scatter** — X: `Avg Power Efficiency`, Y: `Avg Thermal Efficiency`, color: architecture

**Filters:**
- `dim_workload[workload_type]` — multi-select
- `dim_gpu[architecture]` — multi-select
- Year/month slicer

**Business questions answered:**
- Which architecture delivers the best performance per watt?
- Which workload type creates the largest performance gap between architectures?
- Has power efficiency improved quarter over quarter?

---

## Page 4: Failure and Risk Analysis

**Purpose:** Identify at-risk GPUs and support predictive maintenance decisions.

**KPI Cards:**
| KPI | Threshold |
|-----|-----------|
| High Risk GPU Count | Alert if > 5 |
| Avg Failure Rate | Alert if > 0.03 |
| Total Errors | MoM delta badge |
| Error Rate per 1000 Records | Trend arrow |

**Visuals:**
1. **Table** — Top 20 GPUs sorted by `Avg Failure Rate` descending, with columns: gpu_id, architecture, location, avg_temperature, total_errors, failure_rate — with conditional bar formatting
2. **Line chart** — `Total Errors` by month, with `MoM Error Change %` as a data label
3. **Clustered bar** — `Total Errors` by architecture × location (small multiples)
4. **Gauge visual** — Fleet `Avg Failure Rate` vs target of 0.02
5. **Ribbon chart** — Architecture rank by `Total Errors` over months (shows rank changes)

**Filters:**
- `dim_gpu[architecture]`
- `dim_location[data_center_location]`
- `dim_time[year]` and `dim_time[month]`
- Failure rate threshold slicer (numeric input: show GPUs above X)

**Drill-down logic:**
- Top-20 table drills from gpu_id → job_id → timestamp
- Bar chart cross-filters the table

**Business questions answered:**
- Which GPUs have the highest failure probability this month?
- Is failure rate increasing or decreasing over time?
- Which data center location has the highest error concentration?
- Which architecture shows the most reliability degradation under HPC workloads?

---

## Export and Refresh

- **Scheduled refresh:** Daily at 06:00 UTC from processed CSV or SQLite source
- **Row-level security:** Restrict `dim_location` rows by user region (optional)
- **Export:** Each page supports PDF export; matrix tables support Excel export
