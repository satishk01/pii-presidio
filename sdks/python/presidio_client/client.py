"""Sync and async clients for the PII Redaction Gateway.

NOTE on offsets: AnalyzerResultItem.start/end are Python code-point offsets
computed server-side. Redaction always happens on the server (redact()); do not
use the offsets to slice strings in other runtimes (UTF-16 vs code points).
"""

import time
from typing import Any, Dict, List, Optional, Union

import httpx

from .errors import PresidioError
from .models import (
    AnalyzerResultItem,
    OperatorConfig,
    RedactJsonResponse,
    RedactResponse,
)

_RETRYABLE = {502, 503, 504}


def _ops(operators: Optional[Dict[str, Union[OperatorConfig, Dict[str, Any]]]]):
    if operators is None:
        return None
    return {
        k: (v.model_dump(exclude_none=True) if isinstance(v, OperatorConfig) else v)
        for k, v in operators.items()
    }


def _analyze_payload(
    text, language, policy, entities, score_threshold, context,
    allow_list, ad_hoc_recognizers, return_decision_process, extra,
) -> Dict[str, Any]:
    payload = {
        "text": text,
        "language": language,
        "policy": policy,
        "entities": entities,
        "score_threshold": score_threshold,
        "context": context,
        "allow_list": allow_list,
        "ad_hoc_recognizers": ad_hoc_recognizers,
        "return_decision_process": return_decision_process,
    }
    payload.update(extra or {})
    return {k: v for k, v in payload.items() if v is not None}


class _Base:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 60.0,
        retries: int = 2,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._headers = {"x-api-key": api_key, "content-type": "application/json"}
        self._timeout = timeout
        self._retries = retries

    def _check(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            try:
                payload = resp.json()
            except ValueError:
                payload = resp.text
            raise PresidioError.from_response(resp.status_code, payload)
        return resp.json()


class PresidioClient(_Base):
    """Blocking client. For in-process detection without a server, use
    presidio-analyzer/presidio-anonymizer packages directly."""

    def __init__(self, base_url: str, api_key: str, timeout: float = 60.0,
                 retries: int = 2, client: Optional[httpx.Client] = None) -> None:
        super().__init__(base_url, api_key, timeout, retries)
        self._client = client or httpx.Client(timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "PresidioClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _request(self, method: str, path: str, body: Optional[dict] = None) -> Any:
        last_exc: Optional[Exception] = None
        for attempt in range(self._retries + 1):
            try:
                resp = self._client.request(
                    method, self._base + path, json=body, headers=self._headers
                )
                if resp.status_code in _RETRYABLE and attempt < self._retries:
                    time.sleep(0.25 * (attempt + 1))
                    continue
                return self._check(resp)
            except httpx.TransportError as exc:
                last_exc = exc
                if attempt < self._retries:
                    time.sleep(0.25 * (attempt + 1))
        raise PresidioError(f"gateway unreachable: {last_exc}", status=0)

    # -- API ------------------------------------------------------------

    def analyze(self, text: Union[str, List[str]], language: Optional[str] = None,
                policy: Optional[str] = None, entities: Optional[List[str]] = None,
                score_threshold: Optional[float] = None,
                context: Optional[List[str]] = None,
                allow_list: Optional[List[str]] = None,
                ad_hoc_recognizers: Optional[List[dict]] = None,
                return_decision_process: Optional[bool] = None):
        return self._request("POST", "/v1/analyze", _analyze_payload(
            text, language, policy, entities, score_threshold, context,
            allow_list, ad_hoc_recognizers, return_decision_process, None))

    def redact(self, text: Union[str, List[str]], language: Optional[str] = None,
               policy: Optional[str] = None, entities: Optional[List[str]] = None,
               score_threshold: Optional[float] = None,
               operators: Optional[Dict[str, Union[OperatorConfig, dict]]] = None,
               context: Optional[List[str]] = None,
               allow_list: Optional[List[str]] = None,
               ad_hoc_recognizers: Optional[List[dict]] = None) -> RedactResponse:
        payload = _analyze_payload(
            text, language, policy, entities, score_threshold, context,
            allow_list, ad_hoc_recognizers, None, {"operators": _ops(operators)})
        return RedactResponse(**self._request("POST", "/v1/redact", payload))

    def redact_json(self, data: Any, language: Optional[str] = None,
                    policy: Optional[str] = None,
                    entities: Optional[List[str]] = None,
                    score_threshold: Optional[float] = None,
                    operators: Optional[Dict[str, Union[OperatorConfig, dict]]] = None,
                    redact_keys: bool = False) -> RedactJsonResponse:
        payload = _analyze_payload(
            None, language, policy, entities, score_threshold, None, None,
            None, None,
            {"data": data, "operators": _ops(operators), "redact_keys": redact_keys})
        return RedactJsonResponse(**self._request("POST", "/v1/redact-json", payload))

    def redact_image(self, image_b64: str,
                     entities: Optional[List[str]] = None,
                     score_threshold: Optional[float] = None,
                     color_fill: Any = None) -> str:
        payload = {"image": image_b64, "analyzer_entities": entities,
                   "score_threshold": score_threshold, "color_fill": color_fill}
        payload = {k: v for k, v in payload.items() if v is not None}
        return self._request("POST", "/v1/redact-image", payload)["image"]

    def deanonymize(self, text: str,
                    deanonymizers: Dict[str, Union[OperatorConfig, dict]],
                    anonymizer_results: List[dict]) -> dict:
        return self._request("POST", "/v1/deanonymize", {
            "text": text,
            "deanonymizers": _ops(deanonymizers),
            "anonymizer_results": anonymizer_results,
        })

    def entities(self, language: str = "en") -> List[str]:
        return self._request("GET", f"/v1/entities?language={language}")

    def policies(self) -> List[str]:
        return self._request("GET", "/v1/policies")["policies"]

    def health(self) -> dict:
        # returns the status map even when a backend is degraded (HTTP 503)
        resp = self._client.get(self._base + "/v1/health", headers=self._headers)
        return resp.json()


class AsyncPresidioClient(_Base):
    """Async variant of :class:`PresidioClient`."""

    def __init__(self, base_url: str, api_key: str, timeout: float = 60.0,
                 retries: int = 2, client: Optional[httpx.AsyncClient] = None) -> None:
        super().__init__(base_url, api_key, timeout, retries)
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "AsyncPresidioClient":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.aclose()

    async def _request(self, method: str, path: str, body: Optional[dict] = None) -> Any:
        import asyncio

        last_exc: Optional[Exception] = None
        for attempt in range(self._retries + 1):
            try:
                resp = await self._client.request(
                    method, self._base + path, json=body, headers=self._headers
                )
                if resp.status_code in _RETRYABLE and attempt < self._retries:
                    await asyncio.sleep(0.25 * (attempt + 1))
                    continue
                return self._check(resp)
            except httpx.TransportError as exc:
                last_exc = exc
                if attempt < self._retries:
                    await asyncio.sleep(0.25 * (attempt + 1))
        raise PresidioError(f"gateway unreachable: {last_exc}", status=0)

    async def analyze(self, text: Union[str, List[str]],
                      language: Optional[str] = None,
                      policy: Optional[str] = None,
                      entities: Optional[List[str]] = None,
                      score_threshold: Optional[float] = None, **kw):
        return await self._request("POST", "/v1/analyze", _analyze_payload(
            text, language, policy, entities, score_threshold,
            kw.get("context"), kw.get("allow_list"),
            kw.get("ad_hoc_recognizers"), kw.get("return_decision_process"), None))

    async def redact(self, text: Union[str, List[str]],
                     language: Optional[str] = None,
                     policy: Optional[str] = None,
                     entities: Optional[List[str]] = None,
                     score_threshold: Optional[float] = None,
                     operators: Optional[Dict[str, Union[OperatorConfig, dict]]] = None,
                     **kw) -> RedactResponse:
        payload = _analyze_payload(
            text, language, policy, entities, score_threshold,
            kw.get("context"), kw.get("allow_list"),
            kw.get("ad_hoc_recognizers"), None, {"operators": _ops(operators)})
        return RedactResponse(**await self._request("POST", "/v1/redact", payload))

    async def redact_json(self, data: Any, language: Optional[str] = None,
                          policy: Optional[str] = None,
                          entities: Optional[List[str]] = None,
                          score_threshold: Optional[float] = None,
                          operators: Optional[Dict[str, Union[OperatorConfig, dict]]] = None,
                          redact_keys: bool = False) -> RedactJsonResponse:
        payload = _analyze_payload(
            None, language, policy, entities, score_threshold, None, None, None, None,
            {"data": data, "operators": _ops(operators), "redact_keys": redact_keys})
        return RedactJsonResponse(**await self._request("POST", "/v1/redact-json", payload))

    async def redact_image(self, image_b64: str,
                           entities: Optional[List[str]] = None,
                           score_threshold: Optional[float] = None,
                           color_fill: Any = None) -> str:
        payload = {k: v for k, v in {
            "image": image_b64, "analyzer_entities": entities,
            "score_threshold": score_threshold, "color_fill": color_fill,
        }.items() if v is not None}
        return (await self._request("POST", "/v1/redact-image", payload))["image"]

    async def deanonymize(self, text: str,
                          deanonymizers: Dict[str, Union[OperatorConfig, dict]],
                          anonymizer_results: List[dict]) -> dict:
        return await self._request("POST", "/v1/deanonymize", {
            "text": text,
            "deanonymizers": _ops(deanonymizers),
            "anonymizer_results": anonymizer_results,
        })

    async def entities(self, language: str = "en") -> List[str]:
        return await self._request("GET", f"/v1/entities?language={language}")

    async def policies(self) -> List[str]:
        return (await self._request("GET", "/v1/policies"))["policies"]

    async def health(self) -> dict:
        # returns the status map even when a backend is degraded (HTTP 503)
        resp = await self._client.get(
            self._base + "/v1/health", headers=self._headers)
        return resp.json()
