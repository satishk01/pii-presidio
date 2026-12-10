import pytest

from app.keyring import KeyResolutionError, resolve_operators
from app import settings as settings_mod


def test_key_ref_resolves_from_keyring():
    out = resolve_operators({"PERSON": {"type": "encrypt", "key_ref": "default"}})
    assert out["PERSON"]["key"] == "WmZq4t7w!z%C&F)J"
    assert "key_ref" not in out["PERSON"]


def test_unknown_key_ref_raises():
    with pytest.raises(KeyResolutionError):
        resolve_operators({"PERSON": {"type": "encrypt", "key_ref": "missing"}})


def test_inline_key_blocked_when_disabled(monkeypatch):
    monkeypatch.setattr(settings_mod.settings, "allow_inline_keys", False)
    with pytest.raises(KeyResolutionError):
        resolve_operators({"PERSON": {"type": "encrypt", "key": "abc"}})


def test_non_crypto_operators_untouched():
    out = resolve_operators({"DEFAULT": {"type": "replace", "new_value": "X"}})
    assert out["DEFAULT"] == {"type": "replace", "new_value": "X"}
