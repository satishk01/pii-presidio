"""Contract tests: golden requests against a LIVE gateway.

These guard against upstream Presidio schema drift - run them in CI whenever
the PRESIDIO_TAG is bumped:

    pip install pytest httpx
    GATEWAY_URL=http://localhost:8080 GATEWAY_API_KEY=dev-local-key-change-me \
        pytest contract-tests/ -v
"""

import os
import uuid

import httpx
import pytest

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")
API_KEY = os.environ.get("GATEWAY_API_KEY", "dev-local-key-change-me")


@pytest.fixture(scope="module")
def client():
    with httpx.Client(
        base_url=GATEWAY_URL,
        headers={"X-API-Key": API_KEY},
        timeout=60,
    ) as c:
        yield c


def test_health_reports_backends(client):
    resp = client.get("/v1/health")
    assert resp.status_code in (200, 503)
    body = resp.json()
    assert "backends" in body
    assert set(body["backends"]) == {"analyzer", "anonymizer", "image_redactor"}


def test_auth_rejected_without_key():
    with httpx.Client(base_url=GATEWAY_URL, timeout=10) as c:
        resp = c.post("/v1/analyze", json={"text": "hi"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_analyze_finds_email(client):
    resp = client.post("/v1/analyze", json={
        "text": "contact jane.doe@example.com",
        "entities": ["EMAIL_ADDRESS"],
        "score_threshold": 0.0,
    })
    assert resp.status_code == 200
    results = resp.json()
    assert any(r["entity_type"] == "EMAIL_ADDRESS" for r in results)
    email = next(r for r in results if r["entity_type"] == "EMAIL_ADDRESS")
    # verify offset contract: server offsets slice the submitted text correctly
    assert "contact jane.doe@example.com"[email["start"]:email["end"]] == "jane.doe@example.com"


def test_redact_single_text(client):
    resp = client.post("/v1/redact", json={
        "text": "My email is jane.doe@example.com and I'm Jane Doe",
        "entities": ["EMAIL_ADDRESS"],
        "operators": {"EMAIL_ADDRESS": {"type": "replace", "new_value": "[EMAIL]"}},
    })
    assert resp.status_code == 200
    body = resp.json()
    assert "[EMAIL]" in body["text"]
    assert "jane.doe@example.com" not in body["text"]
    assert body["results"][0]["entities_found"]


def test_redact_batch_returns_array(client):
    resp = client.post("/v1/redact", json={
        "text": ["email a@b.com", "no PII here"],
        "entities": ["EMAIL_ADDRESS"],
        "operators": {"DEFAULT": {"type": "redact"}},
    })
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["texts"], list) and len(body["texts"]) == 2
    assert "a@b.com" not in body["texts"][0]
    assert body["texts"][1] == "no PII here"


def test_redact_json_nested(client):
    resp = client.post("/v1/redact-json", json={
        "data": {
            "user": {"email": "jane.doe@example.com"},
            "phones": ["call 555-867-5309"],
            "count": 3,
        },
        "entities": ["EMAIL_ADDRESS", "PHONE_NUMBER"],
        "operators": {"DEFAULT": {"type": "replace", "new_value": "<X>"}},
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["user"]["email"] == "<X>"
    assert body["data"]["phones"][0] == "call <X>"
    assert body["data"]["count"] == 3
    assert body["strings_scanned"] >= 2


def test_correlation_id_echoed(client):
    cid = str(uuid.uuid4())
    resp = client.post("/v1/redact", json={"text": "hello"},
                       headers={"X-Correlation-ID": cid})
    assert resp.headers.get("x-correlation-id") == cid


def test_policy_profiles_listed(client):
    resp = client.get("/v1/policies")
    assert resp.status_code == 200
    assert "default" in resp.json()["policies"]


def test_entities_endpoint(client):
    resp = client.get("/v1/entities", params={"language": "en"})
    assert resp.status_code == 200
    assert "PERSON" in resp.json()


def test_error_shape_on_unknown_policy(client):
    resp = client.post("/v1/redact", json={"text": "x", "policy": "nope"})
    assert resp.status_code == 400
    err = resp.json()["error"]
    assert err["code"] == "unknown_policy"
    assert err["correlation_id"]


def test_encrypt_deanonymize_roundtrip(client):
    redact = client.post("/v1/redact", json={
        "text": "SSN 449-72-1936 is mine",
        "entities": ["US_SSN"],
        "operators": {"US_SSN": {"type": "encrypt", "key_ref": "default"}},
    })
    assert redact.status_code == 200
    body = redact.json()
    assert "449-72-1936" not in body["text"]

    anon_items = body["results"][0]["items"]
    deanon = client.post("/v1/deanonymize", json={
        "text": body["text"],
        "deanonymizers": {"US_SSN": {"type": "decrypt", "key_ref": "default"}},
        "anonymizer_results": anon_items,
    })
    assert deanon.status_code == 200
    assert "449-72-1936" in deanon.json()["text"]
