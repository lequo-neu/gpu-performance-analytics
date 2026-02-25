# GPU Performance Analytics System

A local end-to-end data engineering pipeline that ingests, transforms, and analyzes 1 million rows of synthetic GPU telemetry data across 500 devices and 7 global data centers. Output is a queryable SQLite star schema database and a PowerBI-ready dataset.

---

## Key Insights

### 1. Workload type is the dominant driver of performance score — not architecture

Across all five architectures, average GPU utilization is nearly identical (~69%). The real performance gap comes from workload type. DL_Training achieves a performance score of **0.704** while Data_Processing scores only **0.396** — a **77% gap** driven by utilization differences (90% vs 46%) rather than hardware capability.

This suggests that underperforming GPUs flagged in monitoring dashboards should first be investigated for workload assignment mismatches before assuming hardware degradation.

![arch_workload_heatmap](assets/arch_workload_heatmap.png)

### 2. Turing delivers the best performance-per-watt despite being an older architecture

Turing achieves the highest performance score (**0.562**) at the lowest average power draw (**271W**) — compared to Hopper at 683W for a score of **0.542**. This means Turing is approximately **2x more power-efficient** than Hopper for the workloads simulated here.

For data center operators optimizing cost per job, retiring Hopper in favor of Turing for non-HPC workloads would reduce power consumption without sacrificing performance output.

![arch_performance](assets/arch_performance.png)

### 3. Temperature is weakly correlated with error count (r = 0.37), but high-temperature records cluster disproportionately in anomaly detections

The Pearson correlation between temperature and error count is moderate (r = 0.37). However, Z-score anomaly detection reveals that records flagged as anomalies concentrate heavily above 88°C — indicating that thermal risk is non-linear. GPUs operating in the 30–85°C range show stable error rates, while the tail above 88°C accounts for a disproportionate share of hardware faults.

Operationally, a static temperature alert threshold at 85°C would capture the majority of high-risk events while minimizing false positives.

![anomaly_detection](assets/anomaly_detection.png)

### 4. GPU utilization and memory utilization are moderately correlated (r = 0.58), but the relationship breaks down under DL_Inference workloads

Fleet-wide correlation between GPU and memory utilization is 0.58, suggesting that high compute demand generally drives high memory demand. The exception is DL_Inference: GPU utilization averages 57% while memory utilization drops to 49% — a pattern consistent with batched inference jobs that are compute-bound on individual layers but do not maintain large activation maps in VRAM.

This divergence is useful for capacity planning: inference clusters can be provisioned with lower memory bandwidth requirements than training clusters at equivalent GPU utilization targets.

![correlation_heatmap](assets/correlation_heatmap.png)

### 5. TYO-DC1 has the lowest error count despite operating a smaller GPU fleet

Tokyo (TYO-DC1) records **37,139 total errors** across 58 GPUs — the lowest absolute error count of any data center. HAN-DC1 operates 81 GPUs but records **52,347 errors**, a per-GPU error rate 70% higher than TYO-DC1.

This gap warrants investigation into whether TYO-DC1 benefits from newer hardware, different cooling infrastructure, or a more favorable workload mix. Identifying the source of this performance differential could inform fleet management decisions across other locations.

### 6. Fleet performance is stable over time with no structural degradation trend

Daily GPU utilization remains within a narrow band of 73.5–75.3% across the full 12-month simulation period, with no downward trend. Daily error counts fluctuate between 700–1,100 per day but show no systematic increase. The 7-day moving average confirms steady-state operation.

This baseline is critical for anomaly detection: any deviation beyond ±2 standard deviations from this band should trigger investigation, as the underlying fleet behavior is demonstrably stable under normal conditions.

![time_series_trends](assets/time_series_trends.png)

---

## Project Structure

```
gpu_performance_project/
├── assets/                    # Chart outputs for README
├── data/
│   ├── raw/                   # Raw CSV telemetry logs (generated locally)
│   ├── staging/               # Schema-validated parquet (post-extract)
│   └── processed/             # Cleaned data, KPIs, aggregations, SQLite DB
├── notebooks/
│   ├── 01_data_generation.ipynb
│   ├── 02_etl_pipeline.ipynb
│   ├── 03_data_modeling.ipynb
│   └── 04_data_analysis.ipynb
├── src/
│   ├── extract.py             # Extract stage
│   ├── transform.py           # Transform stage
│   ├── load.py                # Load stage
│   ├── data_model.py          # Star schema builder
│   └── utils.py               # Logging, validation, path constants
├── sql/
│   ├── schema.sql             # DDL for all 5 tables + indexes
│   └── analytical_queries.sql # 8 production analytical queries
├── dashboard/
│   └── powerbi_schema_description.md
└── requirements.txt
```

---

## ETL Pipeline

Data moves through three stages: `raw → staging → processed`

**Extract** (`src/extract.py`)
- Reads `data/raw/gpu_telemetry_raw.csv` and validates all 13 required columns
- Logs ingestion metrics: row count, null counts, duplicates
- Fills numeric nulls with column median; categorical nulls with `UNKNOWN`
- Drops rows with null timestamps or missing primary keys
- Writes to `data/staging/gpu_telemetry_staging.parquet`

**Transform** (`src/transform.py`)
- Removes duplicates and statistical outliers (z-score threshold = 3.5)
- Min-max normalizes `gpu_utilization` and `memory_utilization` to [0, 1], preserving raw values
- Derives four KPI columns:

| KPI | Formula |
|-----|---------|
| `performance_score` | Weighted composite of GPU util, memory util, inverse thermal load |
| `thermal_efficiency` | GPU utilization / temperature |
| `power_efficiency` | GPU utilization / power usage |
| `failure_rate` | Error count / clock speed proxy |

- Saves aggregation tables by architecture, workload, location, and hourly trend
- Writes to `data/processed/gpu_telemetry_processed.parquet`

**Load** (`src/load.py`)
- Constructs star schema via `src/data_model.py`
- Writes all 5 tables to SQLite with transaction rollback on failure
- Exports CSV copies for PowerBI import

---

## Data Model

Star schema: 4 dimension tables + 1 fact table.

```
dim_gpu       (gpu_key PK, gpu_id, architecture, driver_version)
dim_workload  (workload_key PK, workload_type)
dim_time      (time_key PK, timestamp, year, month, day, hour, day_of_week, week)
dim_location  (location_key PK, data_center_location)

fact_gpu_performance (
    fact_id PK, job_id,
    gpu_key FK, workload_key FK, time_key FK, location_key FK,
    temperature, power_usage,
    memory_utilization, memory_utilization_raw,
    gpu_utilization, gpu_utilization_raw,
    clock_speed, error_count,
    performance_score, thermal_efficiency, power_efficiency, failure_rate
)
```

Full DDL: `sql/schema.sql` — Analytical queries: `sql/analytical_queries.sql`

---

## How to Run (macOS M1)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Launch Jupyter
cd gpu_performance_project
jupyter notebook
```

Run notebooks in order:

| Notebook | Output |
|----------|--------|
| `01_data_generation.ipynb` | `data/raw/gpu_telemetry_raw.csv` (1M rows) |
| `02_etl_pipeline.ipynb` | Staging parquet, processed parquet, SQLite DB |
| `03_data_modeling.ipynb` | Schema validation, referential integrity check, SQL queries |
| `04_data_analysis.ipynb` | Statistical analysis, anomaly detection, charts |

**Direct DB query:**
```python
import sqlite3, pandas as pd
conn = sqlite3.connect('data/processed/gpu_performance.db')
df = pd.read_sql_query("SELECT * FROM fact_gpu_performance LIMIT 100", conn)
conn.close()
```

**Load into PowerBI:** Import CSVs from `data/processed/` and set relationships per `dashboard/powerbi_schema_description.md`.

---

## Tech Stack

Python · Pandas · NumPy · Scikit-learn · SciPy · Matplotlib · Seaborn · SQLite · PowerBI

---

## Future Improvements

- Replace SQLite with PostgreSQL for concurrent write support
- Add Apache Spark for 100M+ row scale
- Integrate real NVIDIA DCGM telemetry via Kafka
- Add dbt transformation layer with lineage tracking
- Add Great Expectations for automated data quality gates
- Implement MLflow tracking for the Isolation Forest model
