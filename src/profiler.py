"""Turn a JSON payload into per-field statistics (the data's "shape")."""
from collections import defaultdict

from . import pii


def flatten(obj, prefix="", out=None):
    """Flatten nested JSON into {field_path: [values]}.

    {"a": {"b": 1}}                 -> "a.b"       : [1]
    {"items": [{"x": 1}, {"x": 2}]} -> "items[].x" : [1, 2]
    """
    if out is None:
        out = defaultdict(list)
    if isinstance(obj, dict):
        for k, v in obj.items():
            flatten(v, f"{prefix}.{k}" if prefix else k, out)
    elif isinstance(obj, list):
        for item in obj:
            flatten(item, f"{prefix}[]", out)
    else:
        out[prefix or "$"].append(obj)
    return out


def _type_of(v):
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "float"
    return "string"


def _dominant_type(non_null):
    types = {_type_of(v) for v in non_null}
    if not types:
        return "null"
    if types == {"integer", "float"}:
        return "float"
    return types.pop() if len(types) == 1 else "mixed"


def profile_payload(payload):
    """Return one stats dict per field."""
    rows = []
    for path, values in flatten(payload).items():
        non_null = [v for v in values if v is not None]
        n = len(values)
        dtype = _dominant_type(non_null)
        row = {
            "field_path": path,
            "data_type": dtype,
            "n_values": n,
            "null_rate": round((n - len(non_null)) / n, 4) if n else 0.0,
            "min_val": None, "max_val": None, "avg_val": None,
            "distinct_count": len({str(v) for v in non_null}),
        }
        if dtype in ("integer", "float"):
            nums = [float(v) for v in non_null]
            row["min_val"], row["max_val"] = min(nums), max(nums)
            row["avg_val"] = sum(nums) / len(nums)
        row["pii_type"], row["pii_match_rate"] = pii.detect(non_null)
        row["pii_name_hint"] = pii.name_hint(path)
        rows.append(row)
    return rows


def redact(obj, pii_paths, prefix=""):
    """Copy of the payload with PII fields replaced, so raw PII is never stored."""
    if isinstance(obj, dict):
        return {k: redact(v, pii_paths, f"{prefix}.{k}" if prefix else k)
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(i, pii_paths, f"{prefix}[]") for i in obj]
    key = prefix or "$"
    if key in pii_paths and obj is not None:
        return f"[REDACTED:{pii_paths[key]}]"
    return obj
