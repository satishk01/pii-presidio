"""Policy profile loading and resolution.

A policy is a named bundle of {language, score_threshold, entities, operators}.
Request-level fields always override the policy.
"""

import logging
from typing import Any, Dict, Optional

import yaml

from .settings import settings

logger = logging.getLogger("pii-gateway.policies")


class PolicyNotFound(KeyError):
    pass


class PolicyRegistry:
    def __init__(self, path: str) -> None:
        self._path = path
        self._mtime: Optional[float] = None
        self._policies: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        import os
        with open(self._path, encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        self._policies = raw.get("policies", {})
        if "default" not in self._policies:
            raise RuntimeError(
                f"policies file {self._path} must define a 'default' policy"
            )
        self._mtime = os.path.getmtime(self._path)
        logger.info(
            "Loaded %d policies from %s", len(self._policies), self._path
        )

    def _reload_if_changed(self) -> None:
        """Hot-reload the policies file when it changes on disk."""
        import os
        try:
            mtime = os.path.getmtime(self._path)
        except OSError:
            return
        if self._mtime is not None and mtime != self._mtime:
            logger.info("policies file changed - reloading")
            self._load()

    def names(self) -> list:
        return sorted(self._policies.keys())

    def get(self, name: Optional[str]) -> Dict[str, Any]:
        name = name or "default"
        if name not in self._policies:
            raise PolicyNotFound(name)
        return self._policies[name]

    def resolve(
        self,
        name: Optional[str],
        language: Optional[str],
        entities: Optional[list],
        score_threshold: Optional[float],
        operators: Optional[dict],
    ) -> Dict[str, Any]:
        """Merge policy with request overrides. Request fields win."""
        self._reload_if_changed()
        policy = dict(self.get(name))
        resolved = {
            "language": language or policy.get("language") or "en",
            "entities": entities if entities is not None else policy.get("entities"),
            "score_threshold": (
                score_threshold
                if score_threshold is not None
                else policy.get("score_threshold")
            ),
            "operators": dict(policy.get("operators") or {}),
        }
        if operators is not None:
            # A caller-supplied operator map REPLACES the policy's - a request
            # that says "DEFAULT -> <X>" expects every entity to become <X>,
            # not to keep policy-level per-entity overrides. Keep the policy's
            # DEFAULT as a safety net if the caller didn't supply one.
            request_ops = {
                entity: (
                    op.model_dump(exclude_none=True)
                    if hasattr(op, "model_dump") else dict(op)
                )
                for entity, op in operators.items()
            }
            if "DEFAULT" not in request_ops and "DEFAULT" in resolved["operators"]:
                request_ops["DEFAULT"] = resolved["operators"]["DEFAULT"]
            resolved["operators"] = request_ops
        return resolved


registry = PolicyRegistry(settings.policies_file)
