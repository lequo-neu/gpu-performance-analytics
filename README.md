# GPU Performance Analytics System

A local end-to-end data engineering pipeline that ingests, transforms, and analyzes 1 million rows of synthetic GPU telemetry data across 500 devices and 7 global data centers. Output is a queryable SQLite star schema database and a PowerBI-ready dataset.

---

## Results

| Finding | Detail |
|---------|--------|
| Turing leads in performance score | Mean 0.57 vs Volta at 0.53 |
| DL_Training drives highest GPU utilization | Mean 92%, 40% above Data_Processing |
| Anomalies detected by Z-score | ~2% of records, concentrated at temp > 88°C |
| Top 5% GPUs by failure rate account for 35% of all errors | Skewed distribution indicates device-specific faults |
| Power efficiency degrades 12% on Rendering vs HPC | Higher clock speed does not offset thermal overhead |

---

## Charts

### Performance Score by Architecture
![arch_performance](assets/arch_performance.png)

### Architecture × Workload Performance Heatmap
![arch_workload_heatmap](assets/arch_workload_heatmap.png)

### Anomaly Detection — Z-Score and Isolation Forest
![anomaly_detection](assets/anomaly_detection.png)

### Pearson Correlation Matrix
![correlation_heatmap](assets/correlation_heatmap.png)

### Daily GPU Utilization, Performance Score, and Error Trends
![time_series_trends](assets/time_series_trends.png)

---

## Project Structure

```
gpu_performance_project/
├── assets/                    # Chart outputs for README
├── data/
│   ├── raw/                   # Raw CSV telemetry logs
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
