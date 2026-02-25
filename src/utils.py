"""
utils.py
Shared utility functions for logging, file I/O, validation, and path management.
"""

import os
import logging
import json
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW      = PROJECT_ROOT / "data" / "raw"
DATA_STAGING  = PROJECT_ROOT / "data" / "staging"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DB_PATH       = PROJECT_ROOT / "data" / "processed" / "gpu_performance.db"


def ensure_dirs():
    """Create all required data directories if they do not exist."""
    for path in [DATA_RAW, DATA_STAGING, DATA_PROCESSED]:
        path.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def get_logger(name: str, log_file: str = None) -> logging.Logger:
    """
    Return a configured logger with console and optional file handlers.

    Parameters
    ----------
    name : str
        Logger name, typically __name__ of the calling module.
    log_file : str, optional
        If provided, log messages are also written to this file path.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # Already configured

    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter(
        "%(asctime)s | %(name)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(fmt)
    logger.addHandler(console)

    if log_file:
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------

REQUIRED_COLUMNS = [
    "gpu_id",
    "architecture",
    "driver_version",
    "workload_type",
    "timestamp",
    "temperature",
    "power_usage",
    "memory_utilization",
    "gpu_utilization",
    "clock_speed",
    "error_count",
    "job_id",
    "data_center_location",
]


def validate_schema(df, logger=None) -> bool:
    """
    Verify that a DataFrame contains all required columns.

    Returns True if valid, False otherwise.
    """
    log = logger or get_logger("utils.validate_schema")
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        log.error("Schema validation failed. Missing columns: %s", missing)
        return False
    log.info("Schema validation passed. All %d required columns present.", len(REQUIRED_COLUMNS))
    return True


# ---------------------------------------------------------------------------
# Ingestion metrics
# ---------------------------------------------------------------------------

def log_ingestion_metrics(df, source_file: str, logger=None):
    """Log row count, null counts, and duplicate count for a loaded DataFrame."""
    log = logger or get_logger("utils.log_ingestion_metrics")
    metrics = {
        "source_file": source_file,
        "rows_loaded": len(df),
        "columns": list(df.columns),
        "null_counts": df.isnull().sum().to_dict(),
        "duplicate_rows": int(df.duplicated().sum()),
        "loaded_at": datetime.utcnow().isoformat(),
    }
    log.info("Ingestion metrics: %s", json.dumps(metrics, indent=2))
    return metrics


# ---------------------------------------------------------------------------
# Misc helpers
# ---------------------------------------------------------------------------

def timer(func):
    """Decorator that logs elapsed time for a function call."""
    import time
    import functools

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        log = get_logger("utils.timer")
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        log.info("Function '%s' completed in %.2f seconds.", func.__name__, elapsed)
        return result

    return wrapper
