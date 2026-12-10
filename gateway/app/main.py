"""PII redaction gateway.

Thin, stateless facade in front of the upstream Presidio services
(analyzer / anonymizer / image-redactor). Responsibilities:

- Single /v1/redact call that orchestrates analyze -> anonymize
- API-key auth, request-size caps, correlation IDs
- Policy profiles (config/policies.yaml) for detection scope + operators
- Server-side keyring resolution for encrypt/decrypt key_ref
- Metadata-only logging: request bodies containing PII are NEVER logged
"""

import asyncio
import base64
import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, List

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from . import upstream
from .json_redactor import collect_strings, rebuild_with_redacted
from .keyring import KeyResolutionError, resolve_operators
from .policies import PolicyNotFound, registry
from .schemas import (
    AnalyzeRequest,
    DeanonymizeRequest,
    RedactImageRequest,
    RedactJsonRequest,
    RedactRequest,
)
from .settings import settings

logger = logging.getLogger("pii-gateway")

UNAUTHENTICATED_PATHS = {"/v1/health"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    if not settings.api_keys:
        logger.warning("GATEWAY_API_KEYS is empty - all /v1 requests will be rejected")
    yield
    await upstream.close_client()


app = FastAPI(
    title="PII Redaction Gateway",
    version="1.0.0",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
    lifespan=lifespan,
)


# --------------------------------------------------------------------------
# Middleware
# --------------------------------------------------------------------------


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    correlation_id = request.headers.get("x-correlation-id") or str(uuid.uuid4())
    request.state.correlation_id = correlation_id
    start = time.perf_counter()

    def respond(status: int, code: str, message: str):
        logger.info(
            "request method=%s path=%s status=%d correlation_id=%s elapsed_ms=%.1f",
            request.method, request.url.path, status, correlation_id,
            (time.perf_counter() - start) * 1000,
        )
        return JSONResponse(
            status_code=status,
            content={"error": {"code": code, "message": message,
                               "correlation_id": correlation_id}},
            headers={"x-correlation-id": correlation_id},
        )

    # Body size cap (cheap check on Content-Length before reading the body)
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > settings.max_body_bytes:
        return respond(413, "payload_too_large",
                       f"request body exceeds {settings.max_body_bytes} bytes")

    # Auth on everything under /v1 except the health probe
    if request.url.path.startswith("/v1") and request.url.path not in UNAUTHENTICATED_PATHS:
        if request.headers.get("x-api-key") not in settings.api_keys:
            return respond(401, "unauthorized", "missing or invalid X-API-Key")

    response = await call_next(request)
    response.headers["x-correlation-id"] = correlation_id
    logger.info(
        "request method=%s path=%s status=%d correlation_id=%s elapsed_ms=%.1f",
        request.method, request.url.path, response.status_code, correlation_id,
        (time.perf_counter() - start) * 1000,
    )
    return response


# --------------------------------------------------------------------------
# Error handling -> uniform {error: {code, message, correlation_id}}
# --------------------------------------------------------------------------


def _error(status: int, code: str, message: str, request: Request) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message,
                           "correlation_id": getattr(request.state, "correlation_id", None)}},
    )


@app.exception_handler(upstream.UpstreamError)
async def upstream_error_handler(request: Request, exc: upstream.UpstreamError):
    status = exc.status if 400 <= exc.status < 500 else 502
    return _error(status, "upstream_error", f"{exc.service}: {exc.message}", request)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return _error(400, "invalid_request", str(exc.errors())[:1000], request)


@app.exception_handler(PolicyNotFound)
async def policy_error_handler(request: Request, exc: PolicyNotFound):
    return _error(400, "unknown_policy",
                  f"unknown policy '{exc.args[0]}'; available: {registry.names()}", request)


@app.exception_handler(KeyResolutionError)
async def key_error_handler(request: Request, exc: KeyResolutionError):
    return _error(400, "key_resolution_failed", str(exc), request)


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    logger.exception("unhandled error")
    return _error(500, "internal_error", "internal error", request)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _check_text_lengths(text) -> List[str]:
    texts = [text] if isinstance(text, str) else list(text)
    for t in texts:
        if not isinstance(t, str) or not t:
            raise _Validation("each text must be a non-empty string")
        if len(t) > settings.max_text_chars:
            raise _Validation(f"text exceeds {settings.max_text_chars} characters")
    return texts


class _Validation(ValueError):
    pass


def _analyzer_payload(
    resolved: Dict[str, Any], texts: List[str], request_fields: Dict[str, Any],
    correlation_id: str,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "text": texts if len(texts) > 1 else texts[0],
        "language": resolved["language"],
        "entities": resolved["entities"],
        "score_threshold": resolved["score_threshold"],
        "correlation_id": correlation_id,
    }
    payload.update({k: v for k, v in request_fields.items() if v is not None})
    return {k: v for k, v in payload.items() if v is not None}


async def _analyze_texts(payload: Dict[str, Any]) -> List[List[Dict[str, Any]]]:
    """Call /analyze and normalize the response to list-of-lists."""
    results = await upstream.analyze(payload)
    if results and isinstance(results[0], list):
        return results
    return [results]


async def _anonymize_text(text: str, analyzer_results, operators) -> Dict[str, Any]:
    return await upstream.anonymize({
        "text": text,
        "analyzer_results": analyzer_results,
        "anonymizers": operators,
    })


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------


DEMO_PAGE = Path(__file__).resolve().parent.parent / "static" / "demo.html"


@app.get("/", include_in_schema=False)
@app.get("/demo", include_in_schema=False)
async def demo_page(request: Request):
    if not settings.enable_demo or not DEMO_PAGE.is_file():
        return _error(404, "not_found", "demo UI is disabled", request)
    return FileResponse(DEMO_PAGE)


@app.get("/v1/health")
async def health():
    backends = await upstream.health()
    ok = all(v == "up" for v in backends.values())
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ok" if ok else "degraded", "backends": backends},
    )


@app.get("/v1/policies")
async def policies():
    return {"policies": registry.names()}


@app.get("/v1/entities")
async def entities(language: str = "en"):
    return await upstream.supported_entities(language)


@app.post("/v1/analyze")
async def analyze_endpoint(req: AnalyzeRequest, request: Request):
    try:
        texts = _check_text_lengths(req.text)
    except _Validation as exc:
        return _error(400, "invalid_request", str(exc), request)

    resolved = registry.resolve(
        req.policy, req.language, req.entities, req.score_threshold, None
    )
    payload = _analyzer_payload(
        resolved, texts,
        {
            "return_decision_process": req.return_decision_process,
            "context": req.context,
            "allow_list": req.allow_list,
            "allow_list_match": req.allow_list_match,
            "regex_flags": req.regex_flags,
            "ad_hoc_recognizers": req.ad_hoc_recognizers,
        },
        request.state.correlation_id,
    )
    return await upstream.analyze(payload)


@app.post("/v1/redact")
async def redact_endpoint(req: RedactRequest, request: Request):
    try:
        texts = _check_text_lengths(req.text)
    except _Validation as exc:
        return _error(400, "invalid_request", str(exc), request)

    resolved = registry.resolve(
        req.policy, req.language, req.entities, req.score_threshold, req.operators
    )
    operators = resolve_operators(resolved["operators"])

    payload = _analyzer_payload(
        resolved, texts,
        {
            "context": req.context,
            "allow_list": req.allow_list,
            "ad_hoc_recognizers": req.ad_hoc_recognizers,
        },
        request.state.correlation_id,
    )
    analyzed = await _analyze_texts(payload)

    anonymized = await asyncio.gather(
        *[_anonymize_text(t, r, operators) for t, r in zip(texts, analyzed)]
    )

    results = [
        {
            "text": out["text"],
            "entities_found": analyzed[i],
            "items": out.get("items", []),
        }
        for i, out in enumerate(anonymized)
    ]
    if len(texts) == 1:
        return {"text": results[0]["text"], "results": results}
    return {"texts": [r["text"] for r in results], "results": results}


@app.post("/v1/redact-json")
async def redact_json_endpoint(req: RedactJsonRequest, request: Request):
    strings, _ = collect_strings(req.data, req.redact_keys)
    if not strings:
        return {"data": req.data, "strings_scanned": 0, "entities_found": []}
    try:
        _check_text_lengths(strings)
    except _Validation as exc:
        return _error(400, "invalid_request", str(exc), request)

    resolved = registry.resolve(
        req.policy, req.language, req.entities, req.score_threshold, req.operators
    )
    operators = resolve_operators(resolved["operators"])

    payload = _analyzer_payload(
        resolved, strings, {"context": req.context, "allow_list": req.allow_list},
        request.state.correlation_id,
    )
    analyzed = await _analyze_texts(payload)

    anonymized = await asyncio.gather(
        *[_anonymize_text(s, r, operators) for s, r in zip(strings, analyzed)]
    )
    redacted_strings = [out["text"] for out in anonymized]

    entities_found = [item for sub in analyzed for item in sub]
    return {
        "data": rebuild_with_redacted(req.data, redacted_strings, req.redact_keys),
        "strings_scanned": len(strings),
        "entities_found": entities_found,
    }


@app.post("/v1/redact-image")
async def redact_image_endpoint(req: RedactImageRequest, request: Request):
    try:
        base64.b64decode(req.image, validate=True)
    except Exception:
        return _error(400, "invalid_request", "image must be valid base64", request)

    payload: Dict[str, Any] = {"image": req.image}
    if req.entities is not None:
        payload["analyzer_entities"] = req.entities
    if req.color_fill is not None:
        payload["color_fill"] = req.color_fill

    redacted: bytes = await upstream.redact_image(payload)
    return {"image": base64.b64encode(redacted).decode("ascii")}


@app.post("/v1/deanonymize")
async def deanonymize_endpoint(req: DeanonymizeRequest, request: Request):
    operators = resolve_operators(
        {e: op.model_dump(exclude_none=True) for e, op in req.deanonymizers.items()}
    )
    return await upstream.deanonymize({
        "text": req.text,
        "deanonymizers": operators,
        "anonymizer_results": req.anonymizer_results,
    })
