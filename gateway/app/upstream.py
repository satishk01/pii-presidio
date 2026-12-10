"""Async HTTP client for the upstream Presidio services, with retries."""

import asyncio
import logging
from typing import Any, Dict, List, Optional

import httpx

from .settings import settings

logger = logging.getLogger("pii-gateway.upstream")


class UpstreamError(Exception):
    def __init__(self, service: str, status: int, message: str) -> None:
        super().__init__(f"{service} returned {status}: {message}")
        self.service = service
        self.status = status
        self.message = message


_client: Optional[httpx.AsyncClient] = None


async def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.upstream_timeout),
            limits=httpx.Limits(max_connections=200, max_keepalive_connections=50),
        )
    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def _post(service: str, url: str, payload: Dict[str, Any]) -> Any:
    client = await get_client()
    last_exc: Optional[Exception] = None
    for attempt in range(settings.upstream_retries + 1):
        try:
            resp = await client.post(url, json=payload)
            if resp.status_code in (502, 503, 504) and attempt < settings.upstream_retries:
                await asyncio.sleep(0.25 * (attempt + 1))
                continue
            if resp.status_code >= 400:
                raise UpstreamError(service, resp.status_code, resp.text[:500])
            if resp.headers.get("content-type", "").startswith("application/json"):
                return resp.json()
            return resp.content
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt < settings.upstream_retries:
                await asyncio.sleep(0.25 * (attempt + 1))
    raise UpstreamError(service, 502, f"upstream unreachable: {last_exc}")


async def analyze(payload: Dict[str, Any]) -> Any:
    return await _post("analyzer", f"{settings.analyzer_url}/analyze", payload)


async def anonymize(payload: Dict[str, Any]) -> Any:
    return await _post("anonymizer", f"{settings.anonymizer_url}/anonymize", payload)


async def deanonymize(payload: Dict[str, Any]) -> Any:
    return await _post("anonymizer", f"{settings.anonymizer_url}/deanonymize", payload)


async def redact_image(payload: Dict[str, Any]) -> bytes:
    return await _post(
        "image-redactor", f"{settings.image_redactor_url}/redact", payload
    )


async def _get(service: str, url: str, params: Optional[Dict] = None) -> Any:
    client = await get_client()
    try:
        resp = await client.get(url, params=params)
        if resp.status_code >= 400:
            raise UpstreamError(service, resp.status_code, resp.text[:500])
        try:
            return resp.json()
        except ValueError:
            return resp.text
    except httpx.TransportError as exc:
        raise UpstreamError(service, 502, f"upstream unreachable: {exc}")


async def supported_entities(language: Optional[str]) -> Any:
    return await _get(
        "analyzer", f"{settings.analyzer_url}/supportedentities",
        params={"language": language} if language else None,
    )


async def health() -> Dict[str, str]:
    client = await get_client()
    status: Dict[str, str] = {}
    for name, base in (
        ("analyzer", settings.analyzer_url),
        ("anonymizer", settings.anonymizer_url),
        ("image_redactor", settings.image_redactor_url),
    ):
        try:
            resp = await client.get(f"{base}/health", timeout=5.0)
            status[name] = "up" if resp.status_code == 200 else f"degraded({resp.status_code})"
        except Exception:
            status[name] = "down"
    return status
