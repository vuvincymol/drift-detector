"""Command line entry point.

  python run.py poll                      poll the real public APIs (daily job)
  python run.py demo                      build a demo DB: 3 healthy days + 1 drifted day
  python run.py demo --baseline-only      3 healthy days only (then trigger drift live)
  python run.py mock drifted              add one mock snapshot (baseline|drifted) to the demo DB
"""
import argparse
import os
import random
from datetime import datetime, timedelta

from src.db import connect
from src.mock_api import make_orders
from src.pipeline import ingest
from src.poller import poll_all

DEMO_DB = "data/demo.duckdb"
API = "mock_orders"
ICON = {"breaking": "[BREAKING]", "warning": "[WARNING] ", "info": "[info]    "}


def show(events):
    if not events:
        print("   no drift detected")
    for e in events:
        print(f"   {ICON[e['severity']]} {e['drift_type']:<11} {e['field_path']:<22} {e['detail']}")


def cmd_poll(a):
    con = connect(a.db)
    poll_all(con)


def cmd_demo(a):
    for f in (a.db, a.db + ".wal"):
        if os.path.exists(f):
            os.remove(f)
    con = connect(a.db)
    base = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    plan = [("baseline", 1, -3), ("baseline", 2, -2), ("baseline", 3, -1)]
    if not a.baseline_only:
        plan.append(("drifted", 4, 0))
    for scenario, seed, offset in plan:
        when = base + timedelta(days=offset)
        sid, events = ingest(con, API, make_orders(scenario, seed), fetched_at=when)
        print(f"{when:%d %b} | {scenario:<8} | snapshot {sid}")
        show(events)
    print(f"\nDemo DB ready: {a.db}\nDashboard: streamlit run dashboard/app.py")


def cmd_mock(a):
    con = connect(a.db)
    seed = a.seed if a.seed is not None else random.randint(10, 9999)
    sid, events = ingest(con, API, make_orders(a.scenario, seed))
    print(f"mock {a.scenario} snapshot {sid}")
    show(events)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("poll"); s.add_argument("--db", default="data/drift.duckdb"); s.set_defaults(fn=cmd_poll)
    s = sub.add_parser("demo"); s.add_argument("--db", default=DEMO_DB)
    s.add_argument("--baseline-only", action="store_true"); s.set_defaults(fn=cmd_demo)
    s = sub.add_parser("mock"); s.add_argument("scenario", choices=["baseline", "drifted"])
    s.add_argument("--db", default=DEMO_DB); s.add_argument("--seed", type=int); s.set_defaults(fn=cmd_mock)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
