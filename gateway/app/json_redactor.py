"""Recursive JSON redaction.

Walks a JSON payload, collects every string leaf (and optionally object keys),
analyzes them in ONE batch call to the analyzer, anonymizes each string with
its own results, and rebuilds the structure. This avoids a dedicated
presidio-structured service and a second NLP model load.

Key-collision note: if redact_keys=True and two different keys redact to the
same value (e.g. both -> "<PERSON>"), the later key wins, matching standard
JSON object semantics.
"""

from typing import Any, Iterator, List, Tuple


def collect_strings(data: Any, redact_keys: bool) -> Tuple[List[str], int]:
    """Return (strings_in_walk_order, count) preserving rebuild order."""
    order: List[str] = []

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if redact_keys and isinstance(key, str) and key.strip():
                    order.append(key)
                visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)
        elif isinstance(node, str) and node.strip():
            order.append(node)

    visit(data)
    return order, len(order)


def rebuild_with_redacted(data: Any, redacted: List[str], redact_keys: bool) -> Any:
    redacted_iter: Iterator[str] = iter(redacted)
    return _rebuild(data, redacted_iter, redact_keys)


def _rebuild(node: Any, redacted_iter: Iterator[str], redact_keys: bool) -> Any:
    if isinstance(node, dict):
        new = {}
        for key, value in node.items():
            new_key = (
                next(redacted_iter)
                if (redact_keys and isinstance(key, str) and key.strip())
                else key
            )
            new[new_key] = _rebuild(value, redacted_iter, redact_keys)
        return new
    if isinstance(node, list):
        return [_rebuild(item, redacted_iter, redact_keys) for item in node]
    if isinstance(node, str) and node.strip():
        return next(redacted_iter)
    return node
