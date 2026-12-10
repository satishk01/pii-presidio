# presidio-client

Python client for the PII Redaction Gateway (sync + async, httpx-based).

```python
from presidio_client import PresidioClient, AsyncPresidioClient

with PresidioClient("http://localhost:8080", api_key="...") as pii:
    # one call: detect + redact
    out = pii.redact("John Smith, john@acme.com")
    print(out.text)  # "<PERSON>, <EMAIL_ADDRESS>"

    # batch
    print(pii.redact(["a@b.com", "no pii"]).texts)

    # JSON payloads
    print(pii.redact_json({"user": {"email": "a@b.com"}}).data)

    # policy profile
    pii.redact("SSN 449-72-1936", policy="strict")

    # reversible encryption via server-side keyring
    enc = pii.redact("SSN 449-72-1936",
                     operators={"US_SSN": {"type": "encrypt", "key_ref": "default"}})
    dec = pii.deanonymize(
        enc.text,
        deanonymizers={"US_SSN": {"type": "decrypt", "key_ref": "default"}},
        anonymizer_results=enc.results[0].items,
    )
```

For **in-process** usage (no server, best for offline/batch pipelines) use the
upstream packages directly:

```python
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
```

Errors: `PresidioError` with `.status`, `.code`, `.correlation_id`.
