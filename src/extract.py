"""
extract.py
Read raw CSV logs from the data/raw directory, validate schema,
handle missing values, and produce a staging-ready DataFrame.
"""

import pandas as pd
from pathlib import Path

from utils import (
    DATA_RAW,
    DATA_STAGING,
    REQUIRED_COLUMNS,
    get_logger,
    validate_schema,
    log_ingestion_metrics,
    timer,
)

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

@timer
def extract_raw_logs(filename: str = "gpu_telemetry_raw.csv") -> pd.DataFrame:
    """
    Load raw GPU telemetry CSV, validate schema, and apply initial null handling.

    Parameters
    ----------
    filename : str
        Name of the CSV file inside data/raw/.

    Returns
    -------
    pd.DataFrame
        DataFrame ready for the transform stage.
    """
    source_path = DATA_RAW / filename
    if not source_path.exists():
        raise FileNotFoundError(f"Raw data file not found: {source_path}")

    logger.info("Reading raw file: %s", source_path)
    df = pd.read_csv(source_path, parse_dates=["timestamp"])

    if not validate_schema(df, logger):
        raise ValueError("Raw file failed schema validation. Aborting extraction.")

    log_ingestion_metrics(df, str(source_path), logger)

    df = _handle_missing_values(df)
    df = _coerce_types(df)

    staging_path = DATA_STAGING / "gpu_telemetry_staging.parquet"
    df.to_parquet(staging_path, index=False)
    logger.info("Staging file written: %s  (%d rows)", staging_path, len(df))

    return df


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _handle_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply targeted null-handling strategies per column.

    Numeric columns: fill with column median.
    Categorical columns: fill with 'UNKNOWN'.
    Timestamp: drop rows where timestamp is null.
    """
    numeric_cols = [
        "temperature", "power_usage", "memory_utilization",
        "gpu_utilization", "clock_speed", "error_count",
    ]
    categorical_cols = ["architecture", "driver_version", "workload_type", "data_center_location"]

    null_before = df.isnull().sum().sum()

    for col in numeric_cols:
        if col in df.columns:
            median = df[col].median()
            df[col] = df[col].fillna(median)

    for col in categorical_cols:
        if col in df.columns:
            df[col] = df[col].fillna("UNKNOWN")

    df = df.dropna(subset=["timestamp"])
    df = df.dropna(subset=["gpu_id", "job_id"])

    null_after = df.isnull().sum().sum()
    logger.info(
        "Null handling: %d nulls before -> %d nulls after. Rows remaining: %d",
        null_before, null_after, len(df),
    )
    return df


def _coerce_types(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce correct dtypes after null filling."""
    df["error_count"] = df["error_count"].astype(int)
    df["temperature"] = df["temperature"].astype(float)
    df["power_usage"] = df["power_usage"].astype(float)
    df["memory_utilization"] = df["memory_utilization"].astype(float)
    df["gpu_utilization"] = df["gpu_utilization"].astype(float)
    df["clock_speed"] = df["clock_speed"].astype(float)
    df["gpu_id"] = df["gpu_id"].astype(str)
    df["job_id"] = df["job_id"].astype(str)
    return df
