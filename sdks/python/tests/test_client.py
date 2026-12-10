import httpx
import pytest
import respx

from presidio_client import PresidioClient, PresidioError

BASE = "http://gw.test"


def make_client(**kw):
    transport = httpx.MockTransport(lambda r: httpx.Response(500))
    return PresidioClient(BASE, api_key="k", retries=0, client=httpx.Client(transport=transport))


@respx.mock
def test_redact_maps_response():
    respx.post(f"{BASE}/v1/redact").mock(
        return_value=httpx.Response(200, json={
            "text": "<PERSON> went home",
            "results": [{
                "text": "<PERSON> went home",
                "entities_found": [
                    {"entity_type": "PERSON", "start": 0, "end": 4, "score": 0.9}
                ],
                "items": [],
            }],
        })
    )
    client = PresidioClient(BASE, api_key="k", retries=0)
    res = client.redact("John went home")
    assert res.text == "<PERSON> went home"
    assert res.results[0].entities_found[0].entity_type == "PERSON"
    request = respx.calls[0].request
    assert request.headers["x-api-key"] == "k"


@respx.mock
def test_error_maps_to_presidio_error():
    respx.post(f"{BASE}/v1/redact").mock(
        return_value=httpx.Response(400, json={
            "error": {"code": "unknown_policy", "message": "unknown policy",
                      "correlation_id": "cid-9"}
        })
    )
    client = PresidioClient(BASE, api_key="k", retries=0)
    with pytest.raises(PresidioError) as ei:
        client.redact("x", policy="nope")
    assert ei.value.code == "unknown_policy"
    assert ei.value.status == 400
    assert ei.value.correlation_id == "cid-9"


@respx.mock
def test_batch_redact_payload():
    route = respx.post(f"{BASE}/v1/redact").mock(
        return_value=httpx.Response(200, json={
            "texts": ["a", "b"],
            "results": [{"text": "a", "entities_found": [], "items": []},
                        {"text": "b", "entities_found": [], "items": []}],
        })
    )
    client = PresidioClient(BASE, api_key="k", retries=0)
    res = client.redact(["a", "b"])
    assert res.texts == ["a", "b"]
    import json
    sent = json.loads(route.calls[0].request.content)
    assert sent["text"] == ["a", "b"]


@respx.mock
def test_health_and_policies():
    respx.get(f"{BASE}/v1/health").mock(
        return_value=httpx.Response(200, json={"status": "ok", "backends": {}}))
    respx.get(f"{BASE}/v1/policies").mock(
        return_value=httpx.Response(200, json={"policies": ["default", "strict"]}))
    client = PresidioClient(BASE, api_key="k", retries=0)
    assert client.health()["status"] == "ok"
    assert client.policies() == ["default", "strict"]
