#!/usr/bin/env python3
"""Python demo for the PII Redaction Gateway.

Uses the local SDK at ../../sdks/python (no pip install needed) - or install
it first with:  pip install -e sdks/python

Run:
    GATEWAY_URL=http://<ec2-ip>:8080 GATEWAY_API_KEY=<key> python sample.py
"""

import base64
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "sdks" / "python"))

from presidio_client import PresidioClient, PresidioError  # noqa: E402

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")
API_KEY = os.environ.get("GATEWAY_API_KEY", "dev-local-key-change-me")
DATA = json.loads((Path(__file__).parent.parent / "data" / "demo-payloads.json").read_text())


def banner(title: str) -> None:
    print(f"\n{'=' * 60}\n  {title}\n{'=' * 60}")


def main() -> None:
    client = PresidioClient(GATEWAY_URL, api_key=API_KEY)

    banner("1. Health check")
    health = client.health()
    print(json.dumps(health, indent=2))

    banner("2. Available policy profiles")
    print(", ".join(client.policies()))

    banner("3. Redact a single text")
    out = client.redact(DATA["single_text"])
    print("IN :", DATA["single_text"])
    print("OUT:", out.text)
    print("found:", [e.entity_type for e in out.results[0].entities_found])

    banner("4. Redact a batch of texts")
    batch = client.redact(DATA["batch_texts"])
    for original, redacted in zip(DATA["batch_texts"], batch.texts):
        print(f"  {original!r}\n    -> {redacted!r}")

    banner("5. Redact a JSON payload (recursive)")
    res = client.redact_json(DATA["json_payload"])
    print("IN :", json.dumps(DATA["json_payload"]))
    print("OUT:", json.dumps(res.data))
    print(f"strings scanned: {res.strings_scanned}")

    banner("6. Strict policy (max recall)")
    strict = client.redact("Q3 review on Friday for John Smith", policy="strict")
    print("OUT:", strict.text)

    banner("7. Reversible encryption (encrypt -> deanonymize)")
    enc = client.redact(
        DATA["encrypt_text"],
        entities=["US_SSN", "CREDIT_CARD"],
        operators={"DEFAULT": {"type": "encrypt", "key_ref": "default"}},
    )
    print("encrypted:", enc.text)
    dec = client.deanonymize(
        enc.text,
        deanonymizers={"DEFAULT": {"type": "decrypt", "key_ref": "default"}},
        anonymizer_results=enc.results[0].items,
    )
    print("decrypted:", dec["text"])

    banner("8. Redact an image (PII text inside a PNG)")
    img_path = Path(__file__).parent.parent / "data" / "pii-sample.png"
    b64 = base64.b64encode(img_path.read_bytes()).decode()
    try:
        redacted_b64 = client.redact_image(b64)
        out_path = Path(__file__).parent / "redacted-image.png"
        out_path.write_bytes(base64.b64decode(redacted_b64))
        print(f"redacted image written to {out_path}")
    except PresidioError as exc:
        print(f"image redactor unavailable ({exc.status} {exc.code})")

    banner("9. Error handling demo")
    try:
        client.redact("x", policy="does-not-exist")
    except PresidioError as exc:
        print(f"caught PresidioError: status={exc.status} code={exc.code} "
              f"correlation_id={exc.correlation_id}")

    print("\nDemo complete.")


if __name__ == "__main__":
    main()
