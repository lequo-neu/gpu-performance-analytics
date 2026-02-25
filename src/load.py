"""
load.py
Persist star schema tables to SQLite and save processed CSVs to data/processed.
"""

import sqlite3
import pandas as pd
from pathlib import Path

from utils import DB_PATH, DATA_PROCESSED, get_logger, timer

logger = get_logger(__name__)

TABLE_WRITE_ORDER = [
    "dim_gpu",
    "dim_workload",
    "dim_time",
    "dim_location",
    "fact_gpu_performance",
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

@timer
def load_to_sqlite(schema: dict):
    """
    Write all star schema tables to the SQLite database.

    Parameters
    ----------
    schema : dict
        Output of data_model.build_star_schema().
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))

    try:
        for table_name in TABLE_WRITE_ORDER:
            df = schema[table_name]
            _write_table(conn, table_name, df)
        conn.commit()
        logger.info("All tables committed to SQLite: %s", DB_PATH)
    except Exception as exc:
        conn.rollback()
        logger.error("Load failed, transaction rolled back. Error: %s", exc)
        raise
    finally:
        conn.close()


@timer
def load_to_csv(schema: dict):
    """Save each star schema table as a CSV file in data/processed/."""
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    for table_name in TABLE_WRITE_ORDER:
        out_path = DATA_PROCESSED / f"{table_name}.csv"
        schema[table_name].to_csv(out_path, index=False)
        logger.info("CSV saved: %s  (%d rows)", out_path, len(schema[table_name]))


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _write_table(conn: sqlite3.Connection, table_name: str, df: pd.DataFrame):
    """Write a DataFrame to SQLite, replacing existing data."""
    df.to_sql(table_name, conn, if_exists="replace", index=False)
    cursor = conn.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    logger.info("Table '%s' loaded: %d rows.", table_name, count)


def query_db(sql: str) -> pd.DataFrame:
    """
    Execute a SELECT query against the SQLite database and return a DataFrame.

    Parameters
    ----------
    sql : str
        Valid SQL SELECT statement.
    """
    conn = sqlite3.connect(str(DB_PATH))
    try:
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df
