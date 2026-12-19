"""One function that runs the whole flow for a single API response."""
import json
from datetime import datetime, timezone

from .drift import detect, save_events
from .profiler import profile_payload, redact


def ingest(con, api_name, payload, fetched_at=None):
    """profile -> redact PII -> store -> compare with previous snapshot -> save events.

    Returns (snapshot_id, list_of_drift_events).
    """
    fetched_at = fetched_at or datetime.now(timezone.utc).replace(tzinfo=None)

    prev_id = con.execute(
        "SELECT MAX(snapshot_id) FROM raw_snapshots WHERE api_name = ?", [api_name]
    ).fetchone()[0]
    snap_id = con.execute(
        "SELECT COALESCE(MAX(snapshot_id), 0) + 1 FROM raw_snapshots"
    ).fetchone()[0]

    rows = profile_payload(payload)
    pii_paths = {r["field_path"]: r["pii_type"] for r in rows if r["pii_type"]}
    safe_payload = redact(payload, pii_paths)

    con.execute(
        "INSERT INTO raw_snapshots VALUES (?,?,?,?)",
        [snap_id, api_name, fetched_at, json.dumps(safe_payload)],
    )
    con.executemany(
        """INSERT INTO field_stats
           (snapshot_id, field_path, data_type, n_values, null_rate, min_val, max_val,
            avg_val, distinct_count, pii_type, pii_match_rate, pii_name_hint)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(snap_id, r["field_path"], r["data_type"], r["n_values"], r["null_rate"],
          r["min_val"], r["max_val"], r["avg_val"], r["distinct_count"],
          r["pii_type"], r["pii_match_rate"], r["pii_name_hint"]) for r in rows],
    )

    events = []
    if prev_id is not None:
        events = detect(con, prev_id, snap_id)
        save_events(con, api_name, snap_id, prev_id, events)
    return snap_id, events
