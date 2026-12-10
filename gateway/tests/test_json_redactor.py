from app.json_redactor import collect_strings, rebuild_with_redacted


def test_collect_preserves_walk_order():
    data = {"a": "John", "b": ["x", {"c": "Jane"}], "n": 5, "e": ""}
    strings, count = collect_strings(data, redact_keys=False)
    assert strings == ["John", "x", "Jane"]
    assert count == 3


def test_rebuild_replaces_in_order():
    data = {"a": "John", "b": [{"c": "Jane"}]}
    strings, _ = collect_strings(data, False)
    out = rebuild_with_redacted(data, ["<P>", "<P>"], False)
    assert out == {"a": "<P>", "b": [{"c": "<P>"}]}


def test_redact_keys():
    data = {"John Doe": {"email": "j@x.com"}}
    strings, _ = collect_strings(data, redact_keys=True)
    assert strings == ["John Doe", "email", "j@x.com"]
    out = rebuild_with_redacted(data, ["<P>", "<E>", "<E>"], True)
    assert out == {"<P>": {"<E>": "<E>"}}


def test_non_string_scalars_untouched():
    data = {"n": 1, "f": 1.5, "b": True, "z": None}
    strings, count = collect_strings(data, False)
    assert count == 0
    assert rebuild_with_redacted(data, [], False) == data
