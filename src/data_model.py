"""
data_model.py
Build the star schema dimension and fact tables from the processed DataFrame.
Returns structured DataFrames ready for the load step.
"""

import pandas as pd
import numpy as np

from utils import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_star_schema(df: pd.DataFrame) -> dict:
    """
    Construct all dimension tables and the fact table from a processed DataFrame.

    Returns
    -------
    dict with keys: dim_gpu, dim_workload, dim_time, dim_location, fact_gpu_performance
    """
    dim_gpu       = _build_dim_gpu(df)
    dim_workload  = _build_dim_workload(df)
    dim_time      = _build_dim_time(df)
    dim_location  = _build_dim_location(df)

    fact = _build_fact(df, dim_gpu, dim_workload, dim_time, dim_location)

    schema = {
        "dim_gpu":            dim_gpu,
        "dim_workload":       dim_workload,
        "dim_time":           dim_time,
        "dim_location":       dim_location,
        "fact_gpu_performance": fact,
    }

    for name, tbl in schema.items():
        logger.info("Table '%s': %d rows, %d columns", name, len(tbl), tbl.shape[1])

    return schema


# ---------------------------------------------------------------------------
# Dimension builders
# ---------------------------------------------------------------------------

def _build_dim_gpu(df: pd.DataFrame) -> pd.DataFrame:
    """One row per unique GPU device."""
    dim = (
        df[["gpu_id", "architecture", "driver_version"]]
        .drop_duplicates(subset=["gpu_id"])
        .copy()
        .reset_index(drop=True)
    )
    dim.insert(0, "gpu_key", range(1, len(dim) + 1))
    return dim


def _build_dim_workload(df: pd.DataFrame) -> pd.DataFrame:
    """One row per workload type."""
    dim = (
        df[["workload_type"]]
        .drop_duplicates()
        .copy()
        .reset_index(drop=True)
    )
    dim.insert(0, "workload_key", range(1, len(dim) + 1))
    return dim


def _build_dim_time(df: pd.DataFrame) -> pd.DataFrame:
    """Granular time dimension at hourly resolution."""
    dim = (
        df[["timestamp", "year", "month", "day", "hour", "day_of_week", "week"]]
        .drop_duplicates(subset=["year", "month", "day", "hour"])
        .copy()
        .reset_index(drop=True)
    )
    dim.insert(0, "time_key", range(1, len(dim) + 1))
    return dim


def _build_dim_location(df: pd.DataFrame) -> pd.DataFrame:
    """One row per data center location."""
    dim = (
        df[["data_center_location"]]
        .drop_duplicates()
        .copy()
        .reset_index(drop=True)
    )
    dim.insert(0, "location_key", range(1, len(dim) + 1))
    return dim


# ---------------------------------------------------------------------------
# Fact table builder
# ---------------------------------------------------------------------------

def _build_fact(
    df: pd.DataFrame,
    dim_gpu: pd.DataFrame,
    dim_workload: pd.DataFrame,
    dim_time: pd.DataFrame,
    dim_location: pd.DataFrame,
) -> pd.DataFrame:
    """
    Join surrogate keys from all dimensions into the fact table.
    One row per original telemetry record.
    """
    fact = df.copy()

    # Map GPU key
    gpu_map = dim_gpu.set_index("gpu_id")["gpu_key"]
    fact["gpu_key"] = fact["gpu_id"].map(gpu_map)

    # Map workload key
    wl_map = dim_workload.set_index("workload_type")["workload_key"]
    fact["workload_key"] = fact["workload_type"].map(wl_map)

    # Map time key
    dim_time_idx = dim_time.set_index(["year", "month", "day", "hour"])["time_key"]
    fact["time_key"] = fact.set_index(["year", "month", "day", "hour"]).index.map(dim_time_idx).values

    # Map location key
    loc_map = dim_location.set_index("data_center_location")["location_key"]
    fact["location_key"] = fact["data_center_location"].map(loc_map)

    # Select fact columns only
    measure_cols = [
        "temperature", "power_usage",
        "memory_utilization", "memory_utilization_raw",
        "gpu_utilization", "gpu_utilization_raw",
        "clock_speed", "error_count",
        "performance_score", "thermal_efficiency",
        "power_efficiency", "failure_rate",
    ]

    fact = fact[
        ["job_id", "gpu_key", "workload_key", "time_key", "location_key"] + measure_cols
    ].reset_index(drop=True)

    fact.insert(0, "fact_id", range(1, len(fact) + 1))
    return fact
