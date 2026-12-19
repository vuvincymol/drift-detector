from src.profiler import flatten, profile_payload, redact


def test_flatten_nested_and_lists():
    flat = flatten({"a": {"b": 1}, "items": [{"x": 1}, {"x": 2}], "tags": ["p", "q"]})
    assert flat["a.b"] == [1]
    assert flat["items[].x"] == [1, 2]
    assert flat["tags[]"] == ["p", "q"]


def test_profile_stats():
    rows = {r["field_path"]: r for r in
            profile_payload({"v": [{"p": 10}, {"p": 30}, {"p": None}, {"p": 20}]})}
    r = rows["v[].p"]
    assert r["data_type"] == "integer"
    assert r["null_rate"] == 0.25
    assert (r["min_val"], r["max_val"], r["avg_val"]) == (10.0, 30.0, 20.0)


def test_mixed_and_int_float():
    rows = {r["field_path"]: r for r in profile_payload({"a": [1, "x"], "b": [1, 2.5]})}
    assert rows["a[]"]["data_type"] == "mixed"
    assert rows["b[]"]["data_type"] == "float"


def test_redact_hides_pii_fields():
    out = redact({"u": [{"phone": "9876543210", "ok": 1}]}, {"u[].phone": "phone_in"})
    assert out["u"][0]["phone"] == "[REDACTED:phone_in]"
    assert out["u"][0]["ok"] == 1
