"""DuckDB connection and table definitions.

Three tables hold everything:
  raw_snapshots : one row per API call (payload, with PII redacted)
  field_stats   : one row per field per snapshot (the "shape" of the data)
  drift_events  : one row per detected change between two snapshots
"""
import os
import duckdb

DEFAULT_DB = os.environ.get("DRIFT_DB", "data/drift.duckdb")

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS raw_snapshots (
        snapshot_id INTEGER PRIMARY KEY,
        api_name    VARCHAR   NOT NULL,
        fetched_at  TIMESTAMP NOT NULL,
        raw_json    VARCHAR
    )""",
    """CREATE TABLE IF NOT EXISTS field_stats (
        snapshot_id    INTEGER NOT NULL,
        field_path     VARCHAR NOT NULL,
        data_type      VARCHAR,
        n_values       INTEGER,
        null_rate      DOUBLE,
        min_val        DOUBLE,
        max_val        DOUBLE,
        avg_val        DOUBLE,
        distinct_count INTEGER,
        pii_type       VARCHAR,
        pii_match_rate DOUBLE,
        pii_name_hint  VARCHAR
    )""",
    """CREATE TABLE IF NOT EXISTS drift_events (
        event_id         INTEGER PRIMARY KEY,
        snapshot_id      INTEGER NOT NULL,
        prev_snapshot_id INTEGER NOT NULL,
        api_name         VARCHAR NOT NULL,
        field_path       VARCHAR,
        drift_type       VARCHAR,
        severity         VARCHAR,
        detail           VARCHAR,
        old_value        VARCHAR,
        new_value        VARCHAR,
        detected_at      TIMESTAMP
    )""",
]


def connect(path=None, read_only=False):
    path = path or DEFAULT_DB
    if path != ":memory:" and not read_only:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    con = duckdb.connect(path, read_only=read_only)
    if not read_only:
        for stmt in SCHEMA:
            con.execute(stmt)
    return con
