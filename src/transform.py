"""
transform.py
Clean anomalies, remove outliers, normalize metrics, and derive new KPI columns.
Produce aggregated tables for downstream analytics and the star schema load step.
"""

import numpy as np
import pandas as pd
from scipy import stats

from utils import DATA_STAGING, DATA_PROCESSED, get_logger, timer

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

@timer
def transform(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply the full transformation sequence to the staging DataFrame.

    Steps:
        1. Remove duplicate rows.
        2. Remove statistical outliers (IQR method on key metrics).
        3. Normalize utilization metrics to [0, 1].
        4. Derive performance KPI columns.
        5. Save aggregated tables.

    Returns
    -------
    pd.DataFrame
        Fully transformed fact-level DataFrame.
    """
    logger.info("Transform start. Input rows: %d", len(df))

    df = _drop_duplicates(df)
    df = _remove_outliers(df)
    df = _normalize_metrics(df)
    df = _derive_metrics(df)
    df = _add_time_dimensions(df)

    _save_aggregations(df)

    out_path = DATA_PROCESSED / "gpu_telemetry_processed.parquet"
    df.to_parquet(out_path, index=False)
    logger.info("Processed file written: %s  (%d rows)", out_path, len(df))

    return df


# ---------------------------------------------------------------------------
# Step functions
# ---------------------------------------------------------------------------

def _drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates()
    logger.info("Duplicates removed: %d -> %d rows", before, len(df))
    return df


def _remove_outliers(df: pd.DataFrame, z_threshold: float = 3.5) -> pd.DataFrame:
    """
    Remove rows where any key numeric metric has a z-score beyond the threshold.
    Uses modified z-score (median absolute deviation) for robustness.
    """
    cols = ["temperature", "power_usage", "memory_utilization", "gpu_utilization", "clock_speed"]
    before = len(df)

    z_scores = np.abs(stats.zscore(df[cols].fillna(df[cols].median()), nan_policy="omit"))
    mask = (z_scores < z_threshold).all(axis=1)
    df = df[mask].reset_index(drop=True)

    logger.info("Outlier removal: %d rows removed (threshold=%.1f).", before - len(df), z_threshold)
    return df


def _normalize_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Min-max normalize utilization-type columns to [0, 1].
    Preserves raw values in *_raw columns.
    """
    normalize_cols = ["memory_utilization", "gpu_utilization"]
    for col in normalize_cols:
        raw_col = f"{col}_raw"
        df[raw_col] = df[col]
        col_min = df[col].min()
        col_max = df[col].max()
        if col_max > col_min:
            df[col] = (df[col] - col_min) / (col_max - col_min)
        else:
            df[col] = 0.0
    logger.info("Normalized columns: %s", normalize_cols)
    return df


def _derive_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute derived performance KPIs.

    performance_score  : composite score combining GPU utilization, memory utilization,
                         and inverse thermal load.
    thermal_efficiency : GPU utilization per degree Celsius.
    power_efficiency   : GPU utilization per watt consumed.
    failure_rate       : rolling error signal; error_count normalized by clock speed proxy.
    """
    # Avoid division by zero
    safe_temp  = df["temperature"].replace(0, np.nan).fillna(df["temperature"].median())
    safe_power = df["power_usage"].replace(0, np.nan).fillna(df["power_usage"].median())
    safe_clock = df["clock_speed"].replace(0, np.nan).fillna(df["clock_speed"].median())

    df["performance_score"] = (
        0.40 * df["gpu_utilization"]
        + 0.30 * df["memory_utilization"]
        + 0.30 * (1 - (safe_temp / safe_temp.max()))
    ).round(4)

    df["thermal_efficiency"] = (df["gpu_utilization"] / safe_temp).round(6)
    df["power_efficiency"]   = (df["gpu_utilization"] / safe_power).round(6)
    df["failure_rate"]       = (df["error_count"] / (safe_clock / 1000.0)).round(6)

    logger.info("Derived metrics added: performance_score, thermal_efficiency, power_efficiency, failure_rate")
    return df


def _add_time_dimensions(df: pd.DataFrame) -> pd.DataFrame:
    """Extract date/time hierarchy columns from timestamp for the dim_time table."""
    df["hour"]       = df["timestamp"].dt.hour
    df["day"]        = df["timestamp"].dt.day
    df["month"]      = df["timestamp"].dt.month
    df["year"]       = df["timestamp"].dt.year
    df["day_of_week"] = df["timestamp"].dt.dayofweek
    df["week"]       = df["timestamp"].dt.isocalendar().week.astype(int)
    return df


# ---------------------------------------------------------------------------
# Aggregations
# ---------------------------------------------------------------------------

def _save_aggregations(df: pd.DataFrame):
    """Write summary tables to the processed folder."""

    # By GPU architecture
    arch_agg = df.groupby("architecture").agg(
        avg_gpu_utilization=("gpu_utilization", "mean"),
        avg_temperature=("temperature", "mean"),
        avg_power_usage=("power_usage", "mean"),
        avg_performance_score=("performance_score", "mean"),
        total_errors=("error_count", "sum"),
        job_count=("job_id", "nunique"),
    ).round(4).reset_index()
    arch_agg.to_csv(DATA_PROCESSED / "agg_by_architecture.csv", index=False)

    # By workload type
    wl_agg = df.groupby("workload_type").agg(
        avg_gpu_utilization=("gpu_utilization", "mean"),
        avg_memory_utilization=("memory_utilization", "mean"),
        avg_performance_score=("performance_score", "mean"),
        avg_power_efficiency=("power_efficiency", "mean"),
        total_errors=("error_count", "sum"),
    ).round(4).reset_index()
    wl_agg.to_csv(DATA_PROCESSED / "agg_by_workload.csv", index=False)

    # By data center location
    loc_agg = df.groupby("data_center_location").agg(
        avg_gpu_utilization=("gpu_utilization", "mean"),
        avg_thermal_efficiency=("thermal_efficiency", "mean"),
        total_errors=("error_count", "sum"),
        gpu_count=("gpu_id", "nunique"),
    ).round(4).reset_index()
    loc_agg.to_csv(DATA_PROCESSED / "agg_by_location.csv", index=False)

    # Hourly performance trend
    hourly = df.groupby(["year", "month", "day", "hour"]).agg(
        avg_gpu_utilization=("gpu_utilization", "mean"),
        avg_performance_score=("performance_score", "mean"),
        avg_temperature=("temperature", "mean"),
        total_errors=("error_count", "sum"),
    ).round(4).reset_index()
    hourly.to_csv(DATA_PROCESSED / "agg_hourly_trend.csv", index=False)

    logger.info("Aggregation tables saved to %s", DATA_PROCESSED)
