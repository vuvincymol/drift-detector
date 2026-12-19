"""Fetch each source with retries; a failing API never stops the others."""
import time

import requests

from .pipeline import ingest
from .sources import SOURCES


def fetch(url, retries=3, timeout=20):
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": "drift-detector/1.0"})
            r.raise_for_status()
            return r.json()
        except Exception as e:  # network error, bad status, bad JSON
            last = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"failed after {retries} tries: {last}")


def poll_all(con, sources=None):
    """Poll every source. Returns {api_name: events or error string}."""
    results = {}
    for src in sources or SOURCES:
        try:
            payload = fetch(src["url"])
            snap_id, events = ingest(con, src["name"], payload)
            results[src["name"]] = events
            print(f"[ok]   {src['name']}: snapshot {snap_id}, {len(events)} drift event(s)")
        except Exception as e:
            results[src["name"]] = f"ERROR: {e}"
            print(f"[fail] {src['name']}: {e}")
    return results
