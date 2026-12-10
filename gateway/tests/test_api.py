"""API-level tests with the upstream Presidio calls stubbed out."""

import pytest
from fastapi.testclient import TestClient

from app import upstream


@pytest.fixture()
def client():
    from app.main import app
    return TestClient(app)


@pytest.fixture()
def fake_upstream(monkeypatch):
    calls = {"analyze": [], "anonymize": []}

    async def fake_analyze(payload):
        calls["analyze"].append(payload)
        text = payload["text"]
        texts = text if isinstance(text, list) else [text]
        out = []
        for t in texts:
            if "John" in t:
                out.append([{"entity_type": "PERSON", "start": t.index("John"),
                             "end": t.index("John") + 4, "score": 0.85}])
            else:
                out.append([])
        return out if isinstance(text, list) else out[0]

    async def fake_anonymize(payload):
        calls["anonymize"].append(payload)
        return {"text": payload["text"].replace("John", "<PERSON>"),
                "items": []}

    monkeypatch.setattr(upstream, "analyze", fake_analyze)
    monkeypatch.setattr(upstream, "anonymize", fake_anonymize)
    return calls


def test_health_shape(client):
    async def fake_health():
        return {"analyzer": "up", "anonymizer": "up", "image_redactor": "up"}
    import app.main as m
    # health endpoint calls upstream.health directly
    monkey = fake_health
    import app.upstream as up
    orig = up.health
    up.health = fake_health
    try:
        resp = client.get("/v1/health")
    finally:
        up.health = orig
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_auth_required(client):
    resp = client.post("/v1/analyze", json={"text": "hi"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_redact_single(client, api_key_headers, fake_upstream):
    resp = client.post(
        "/v1/redact",
        json={"text": "John went home"},
        headers=api_key_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["text"] == "<PERSON> went home"
    assert body["results"][0]["entities_found"][0]["entity_type"] == "PERSON"
    # analyzer received the policy's entity scope + threshold
    sent = fake_upstream["analyze"][0]
    assert sent["score_threshold"] == 0.4
    assert "PERSON" in sent["entities"]
    assert sent["correlation_id"]


def test_redact_batch(client, api_key_headers, fake_upstream):
    resp = client.post(
        "/v1/redact",
        json={"text": ["John went home", "nothing here"]},
        headers=api_key_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["texts"] == ["<PERSON> went home", "nothing here"]
    # single upstream analyze call with a list (batch), two anonymize calls
    assert len(fake_upstream["analyze"]) == 1
    assert len(fake_upstream["anonymize"]) == 2


def test_unknown_policy(client, api_key_headers):
    resp = client.post(
        "/v1/redact",
        json={"text": "John", "policy": "nope"},
        headers=api_key_headers,
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "unknown_policy"


def test_text_too_long(client, api_key_headers):
    resp = client.post(
        "/v1/redact",
        json={"text": "x" * 200000},
        headers=api_key_headers,
    )
    assert resp.status_code == 400


def test_redact_json(client, api_key_headers, fake_upstream):
    resp = client.post(
        "/v1/redact-json",
        json={"data": {"name": "John", "nested": {"also": "John again"}}},
        headers=api_key_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"] == {"name": "<PERSON>", "nested": {"also": "<PERSON> again"}}
    assert body["strings_scanned"] == 2
    assert len(fake_upstream["analyze"]) == 1  # one batch call for all strings
