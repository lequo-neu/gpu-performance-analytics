-- schema.sql
-- GPU Performance Analytics - Star Schema DDL
-- Compatible with SQLite and PostgreSQL (minor type adjustments noted).

-- ---------------------------------------------------------------------------
-- Dimension: GPU Devices
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_gpu (
    gpu_key          INTEGER PRIMARY KEY,
    gpu_id           TEXT    NOT NULL UNIQUE,
    architecture     TEXT    NOT NULL,
    driver_version   TEXT    NOT NULL
);

-- ---------------------------------------------------------------------------
-- Dimension: Workload Types
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_workload (
    workload_key     INTEGER PRIMARY KEY,
    workload_type    TEXT    NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------------
-- Dimension: Time (hourly granularity)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_time (
    time_key         INTEGER PRIMARY KEY,
    timestamp        TEXT    NOT NULL,   -- ISO 8601 datetime
    year             INTEGER NOT NULL,
    month            INTEGER NOT NULL,
    day              INTEGER NOT NULL,
    hour             INTEGER NOT NULL,
    day_of_week      INTEGER NOT NULL,   -- 0=Monday, 6=Sunday
    week             INTEGER NOT NULL
);

-- ---------------------------------------------------------------------------
-- Dimension: Data Center Locations
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_location (
    location_key          INTEGER PRIMARY KEY,
    data_center_location  TEXT    NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------------
-- Fact: GPU Performance Telemetry
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_gpu_performance (
    fact_id                  INTEGER PRIMARY KEY,
    job_id                   TEXT    NOT NULL,

    -- Foreign keys
    gpu_key                  INTEGER NOT NULL REFERENCES dim_gpu(gpu_key),
    workload_key             INTEGER NOT NULL REFERENCES dim_workload(workload_key),
    time_key                 INTEGER NOT NULL REFERENCES dim_time(time_key),
    location_key             INTEGER NOT NULL REFERENCES dim_location(location_key),

    -- Raw sensor measurements
    temperature              REAL    NOT NULL,   -- Celsius
    power_usage              REAL    NOT NULL,   -- Watts
    memory_utilization       REAL    NOT NULL,   -- Normalized [0,1]
    memory_utilization_raw   REAL    NOT NULL,   -- Original percentage
    gpu_utilization          REAL    NOT NULL,   -- Normalized [0,1]
    gpu_utilization_raw      REAL    NOT NULL,   -- Original percentage
    clock_speed              REAL    NOT NULL,   -- MHz
    error_count              INTEGER NOT NULL,

    -- Derived KPIs
    performance_score        REAL    NOT NULL,   -- Composite [0,1]
    thermal_efficiency       REAL    NOT NULL,   -- GPU util / temperature
    power_efficiency         REAL    NOT NULL,   -- GPU util / watt
    failure_rate             REAL    NOT NULL    -- Error count / clock proxy
);

-- ---------------------------------------------------------------------------
-- Indexes for common query patterns
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_fact_gpu_key      ON fact_gpu_performance(gpu_key);
CREATE INDEX IF NOT EXISTS idx_fact_time_key     ON fact_gpu_performance(time_key);
CREATE INDEX IF NOT EXISTS idx_fact_workload_key ON fact_gpu_performance(workload_key);
CREATE INDEX IF NOT EXISTS idx_fact_location_key ON fact_gpu_performance(location_key);
CREATE INDEX IF NOT EXISTS idx_dim_gpu_arch      ON dim_gpu(architecture);
CREATE INDEX IF NOT EXISTS idx_dim_time_year_month ON dim_time(year, month);
