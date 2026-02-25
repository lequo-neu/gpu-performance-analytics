-- analytical_queries.sql
-- Production-grade analytical queries for GPU performance reporting.
-- Designed against the star schema defined in schema.sql.

-- ---------------------------------------------------------------------------
-- Q1: Overall performance summary by GPU architecture
-- ---------------------------------------------------------------------------
SELECT
    g.architecture,
    COUNT(DISTINCT f.gpu_key)                      AS gpu_count,
    ROUND(AVG(f.gpu_utilization_raw), 2)           AS avg_gpu_util_pct,
    ROUND(AVG(f.memory_utilization_raw), 2)        AS avg_mem_util_pct,
    ROUND(AVG(f.temperature), 2)                   AS avg_temp_c,
    ROUND(AVG(f.power_usage), 2)                   AS avg_power_w,
    ROUND(AVG(f.performance_score), 4)             AS avg_performance_score,
    ROUND(AVG(f.power_efficiency), 6)              AS avg_power_efficiency,
    SUM(f.error_count)                             AS total_errors
FROM fact_gpu_performance f
JOIN dim_gpu g ON f.gpu_key = g.gpu_key
GROUP BY g.architecture
ORDER BY avg_performance_score DESC;


-- ---------------------------------------------------------------------------
-- Q2: Workload performance comparison
-- ---------------------------------------------------------------------------
SELECT
    w.workload_type,
    COUNT(*)                                       AS record_count,
    ROUND(AVG(f.gpu_utilization_raw), 2)           AS avg_gpu_util_pct,
    ROUND(AVG(f.memory_utilization_raw), 2)        AS avg_mem_util_pct,
    ROUND(AVG(f.power_usage), 2)                   AS avg_power_w,
    ROUND(AVG(f.performance_score), 4)             AS avg_performance_score,
    ROUND(AVG(f.thermal_efficiency), 6)            AS avg_thermal_efficiency
FROM fact_gpu_performance f
JOIN dim_workload w ON f.workload_key = w.workload_key
GROUP BY w.workload_type
ORDER BY avg_performance_score DESC;


-- ---------------------------------------------------------------------------
-- Q3: Hourly GPU utilization trend (last 30 days)
-- ---------------------------------------------------------------------------
SELECT
    t.year,
    t.month,
    t.day,
    t.hour,
    ROUND(AVG(f.gpu_utilization_raw), 2)     AS avg_gpu_util_pct,
    ROUND(AVG(f.performance_score), 4)       AS avg_performance_score,
    ROUND(AVG(f.temperature), 2)             AS avg_temp_c,
    SUM(f.error_count)                       AS total_errors
FROM fact_gpu_performance f
JOIN dim_time t ON f.time_key = t.time_key
GROUP BY t.year, t.month, t.day, t.hour
ORDER BY t.year, t.month, t.day, t.hour;


-- ---------------------------------------------------------------------------
-- Q4: Top 20 GPUs by failure rate (risk identification)
-- ---------------------------------------------------------------------------
SELECT
    g.gpu_id,
    g.architecture,
    l.data_center_location,
    COUNT(*)                              AS telemetry_records,
    SUM(f.error_count)                   AS total_errors,
    ROUND(AVG(f.failure_rate), 6)        AS avg_failure_rate,
    ROUND(AVG(f.temperature), 2)         AS avg_temp_c,
    ROUND(AVG(f.gpu_utilization_raw), 2) AS avg_gpu_util_pct
FROM fact_gpu_performance f
JOIN dim_gpu g      ON f.gpu_key      = g.gpu_key
JOIN dim_location l ON f.location_key = l.location_key
GROUP BY g.gpu_id, g.architecture, l.data_center_location
ORDER BY avg_failure_rate DESC
LIMIT 20;


-- ---------------------------------------------------------------------------
-- Q5: Performance bottleneck detection — GPUs below utilization threshold
-- ---------------------------------------------------------------------------
SELECT
    g.gpu_id,
    g.architecture,
    w.workload_type,
    ROUND(AVG(f.gpu_utilization_raw), 2)    AS avg_gpu_util_pct,
    ROUND(AVG(f.memory_utilization_raw), 2) AS avg_mem_util_pct,
    ROUND(AVG(f.performance_score), 4)      AS avg_performance_score
FROM fact_gpu_performance f
JOIN dim_gpu      g ON f.gpu_key      = g.gpu_key
JOIN dim_workload w ON f.workload_key = w.workload_key
GROUP BY g.gpu_id, g.architecture, w.workload_type
HAVING avg_gpu_util_pct < 40.0
ORDER BY avg_gpu_util_pct ASC
LIMIT 30;


-- ---------------------------------------------------------------------------
-- Q6: Data center health summary
-- ---------------------------------------------------------------------------
SELECT
    l.data_center_location,
    COUNT(DISTINCT f.gpu_key)                AS active_gpus,
    ROUND(AVG(f.gpu_utilization_raw), 2)     AS avg_gpu_util_pct,
    ROUND(AVG(f.temperature), 2)             AS avg_temp_c,
    ROUND(AVG(f.power_usage), 2)             AS avg_power_w,
    SUM(f.error_count)                       AS total_errors,
    ROUND(AVG(f.failure_rate), 6)            AS avg_failure_rate,
    ROUND(AVG(f.performance_score), 4)       AS avg_performance_score
FROM fact_gpu_performance f
JOIN dim_location l ON f.location_key = l.location_key
GROUP BY l.data_center_location
ORDER BY total_errors DESC;


-- ---------------------------------------------------------------------------
-- Q7: Architecture-level performance gap analysis
-- ---------------------------------------------------------------------------
SELECT
    g.architecture,
    w.workload_type,
    ROUND(AVG(f.performance_score), 4)       AS avg_performance_score,
    ROUND(MAX(f.performance_score), 4)       AS max_performance_score,
    ROUND(MIN(f.performance_score), 4)       AS min_performance_score,
    ROUND(AVG(f.power_efficiency), 6)        AS avg_power_efficiency,
    ROUND(AVG(f.thermal_efficiency), 6)      AS avg_thermal_efficiency
FROM fact_gpu_performance f
JOIN dim_gpu      g ON f.gpu_key      = g.gpu_key
JOIN dim_workload w ON f.workload_key = w.workload_key
GROUP BY g.architecture, w.workload_type
ORDER BY g.architecture, avg_performance_score DESC;


-- ---------------------------------------------------------------------------
-- Q8: Monthly error trend by architecture
-- ---------------------------------------------------------------------------
SELECT
    t.year,
    t.month,
    g.architecture,
    SUM(f.error_count)                       AS total_errors,
    ROUND(AVG(f.failure_rate), 6)            AS avg_failure_rate,
    COUNT(*)                                 AS records
FROM fact_gpu_performance f
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_gpu  g ON f.gpu_key  = g.gpu_key
GROUP BY t.year, t.month, g.architecture
ORDER BY t.year, t.month, total_errors DESC;
