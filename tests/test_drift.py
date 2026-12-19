import re
from datetime import datetime

from src.mock_api import make_orders
from src.pipeline import ingest

API = "mock_orders"


def run(con, plan):
    events = []
    for i, (scenario, seed) in enumerate(plan):
        _, events = ingest(con, API, make_orders(scenario, seed), fetched_at=datetime(2026, 12, 1 + i))
    return events          # events of the LAST snapshot


def test_no_false_alarms_on_stable_data(con):
    events = run(con, [("baseline", 1), ("baseline", 2), ("baseline", 3)])
    assert [e for e in events if e["severity"] in ("breaking", "warning")] == []


def test_detects_every_drift_type(con):
    events = run(con, [("baseline", 1), ("baseline", 2), ("drifted", 3)])
    found = {(e["field_path"], e["drift_type"], e["severity"]) for e in events}
    assert ("orders[].status", "structural", "breaking") in found        # removed
    assert ("orders[].order_status", "structural", "info") in found      # added (rename)
    assert ("orders[].channel", "structural", "info") in found           # added
    assert ("orders[].order_id", "structural", "breaking") in found      # int -> string
    assert ("orders[].amount", "semantic", "breaking") in found          # x100
    assert ("orders[].discount", "statistical", "warning") in found      # null jump
    assert ("orders[].notes", "pii", "breaking") in found                # phone numbers


def test_events_are_saved(con):
    run(con, [("baseline", 1), ("drifted", 2)])
    n = con.execute("SELECT COUNT(*) FROM drift_events").fetchone()[0]
    assert n >= 7


def test_raw_pii_is_never_stored(con):
    run(con, [("baseline", 1), ("drifted", 2)])
    raw = con.execute("SELECT raw_json FROM raw_snapshots ORDER BY snapshot_id DESC LIMIT 1").fetchone()[0]
    assert "REDACTED:phone_in" in raw
    assert not re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", raw)
