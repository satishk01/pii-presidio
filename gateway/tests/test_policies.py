import pytest

from app.policies import PolicyNotFound, PolicyRegistry


@pytest.fixture()
def reg():
    import os
    return PolicyRegistry(os.environ["POLICIES_FILE"])


def test_default_policy_exists(reg):
    assert "default" in reg.names()


def test_unknown_policy_raises(reg):
    with pytest.raises(PolicyNotFound):
        reg.get("nope")


def test_request_overrides_win(reg):
    resolved = reg.resolve(
        "default", language=None, entities=["PERSON"],
        score_threshold=0.9, operators=None,
    )
    assert resolved["language"] == "en"
    assert resolved["entities"] == ["PERSON"]
    assert resolved["score_threshold"] == 0.9


def test_request_operators_replace_policy_operators(reg):
    resolved = reg.resolve(
        "default", language=None, entities=None, score_threshold=None,
        operators={"PERSON": {"type": "redact"}},
    )
    assert resolved["operators"]["PERSON"] == {"type": "redact"}
    # policy's DEFAULT is injected as fallback; other policy ops are dropped
    assert resolved["operators"]["DEFAULT"]["type"] == "replace"
    assert "EMAIL_ADDRESS" not in resolved["operators"]


def test_request_default_operator_wins_over_policy(reg):
    resolved = reg.resolve(
        "default", language=None, entities=None, score_threshold=None,
        operators={"DEFAULT": {"type": "replace", "new_value": "<X>"}},
    )
    assert resolved["operators"] == {"DEFAULT": {"type": "replace", "new_value": "<X>"}}


def test_key_ref_survives_in_operators(reg):
    resolved = reg.resolve("reversible", None, None, None, None)
    assert resolved["operators"]["DEFAULT"]["key_ref"] == "default"
