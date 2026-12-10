"""Server-side key resolution for encrypt/decrypt operators.

Callers reference keys by name (key_ref); the gateway resolves them against a
mounted keyring so raw key material never travels in requests in production
(ALLOW_INLINE_KEYS=false rejects inline "key" fields entirely).
"""

import logging
from typing import Any, Dict

from .settings import settings

logger = logging.getLogger("pii-gateway.keyring")


class KeyResolutionError(ValueError):
    pass


def _resolve_operator(entity: str, op: Dict[str, Any]) -> Dict[str, Any]:
    op = dict(op)
    key_ref = op.pop("key_ref", None)
    if key_ref is not None:
        if key_ref not in settings.deanon_keyring:
            raise KeyResolutionError(
                f"unknown key_ref '{key_ref}' for entity '{entity}'"
            )
        op["key"] = settings.deanon_keyring[key_ref]
    elif "key" in op and not settings.allow_inline_keys:
        raise KeyResolutionError(
            "inline 'key' values are not accepted on this gateway; use 'key_ref'"
        )
    return op


def resolve_operators(operators: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Resolve key_ref entries in an anonymizers/deanonymizers operator map."""
    return {entity: _resolve_operator(entity, op) for entity, op in operators.items()}
