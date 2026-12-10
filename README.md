# PII Redaction Platform

Multi-language PII detection and redaction built on
[Presidio](https://github.com/data-privacy-stack/presidio) (MIT), exposed through
a thin gateway so Python, TypeScript/Node.js, Java, and .NET consumers share one
stable `/v1` contract.

## Architecture

```
                     ┌──────────────────────────────────────────┐
   SDKs / services ─►│  pii-gateway  (FastAPI, :8080)           │
      X-API-Key      │  POST /v1/analyze                        │
                     │  POST /v1/redact          analyze→anon   │
                     │  POST /v1/redact-json     recursive JSON │
                     │  POST /v1/redact-image    passthrough    │
                     │  POST /v1/deanonymize     key_ref support│
                     │  GET  /v1/entities /v1/policies /v1/health│
                     └──┬──────────┬────────────┬───────────────┘
                        │          │            │
               ┌────────▼───┐ ┌────▼─────┐ ┌────▼──────────────┐
               │ presidio-  │ │ presidio-│ │ presidio-image-   │
               │ analyzer   │ │ anonymizer│ │ redactor         │
               │ (upstream) │ │(upstream)│ │ (upstream)        │
               └────────────┘ └──────────┘ └───────────────────┘
        all backends on an internal docker network - no host ports
```

## Quick start (Docker)

```bash
cp .env.example .env
# edit .env: set GATEWAY_API_KEYS
cp config/keyring.example.json config/keyring.json

docker compose up -d --build        # first analyzer pull is ~1.5 GB (spaCy model)
docker compose ps                   # wait until all are healthy

curl -H "X-API-Key: <key>" http://localhost:8080/v1/health
curl -H "X-API-Key: <key>" -H "content-type: application/json" \
  -d '{"text":"John Smith, john@acme.com, SSN 449-72-1936"}' \
  http://localhost:8080/v1/redact
```

**Browser demo UI** at `http://localhost:8080/` — paste your API key, pick a policy, and demo text/batch/JSON redaction, encrypt→decrypt roundtrip, and image redaction. Interactive API docs at `/docs`. Set `ENABLE_DEMO=false` / `ENABLE_DOCS=false` for prod.

## Quick start (no Docker - local dev)

```bash
python -m venv .venv && .venv/Scripts/pip install -r gateway/requirements.txt \
    "presidio-analyzer[server]" "presidio-anonymizer[server]"
.venv/Scripts/python -m spacy download en_core_web_lg

# terminal 1  (ports match .env.example defaults)
PORT=3001 .venv/Scripts/python presidio-upstream/presidio-analyzer/app.py
# terminal 2
PORT=3002 .venv/Scripts/python presidio-upstream/presidio-anonymizer/app.py
# terminal 3
cd gateway && GATEWAY_API_KEYS=dev-key ANALYZER_URL=http://localhost:3001 \
  ANONYMIZER_URL=http://localhost:3002 \
  ../.venv/Scripts/python -m uvicorn app.main:app --port 8080
```

## Repository layout

| Path | What |
|---|---|
| `docker-compose.yml` | Local deployment; only the gateway port is published |
| `config/` | `policies.yaml` (gateway), `analyzer-conf.yaml`, `nlp-conf.yaml` (Presidio), `keyring.example.json` |
| `gateway/` | FastAPI facade + unit tests + Dockerfile |
| `sdks/typescript` | npm package `@yourorg/presidio-client` (fetch, zero runtime deps) |
| `sdks/python` | pip package `presidio-client` (httpx, sync + async) |
| `sdks/java` | Maven `com.yourorg:presidio-client` (java.net.http + Jackson) |
| `sdks/dotnet` | NuGet `YourOrg.Presidio.Client` (HttpClient + System.Text.Json) |
| `samples/` | Runnable demo per language + shared data + test image (see `samples/README.md`) |
| `demo/` | Standalone per-language runbooks: `run-demo.sh` + `.docx` guide for curl/python/typescript/java/dotnet |
| `run-script.txt` | Complete copy-paste runbook: EC2 → Docker → deploy → demo |
| `evaluation/` | `corpus.jsonl` + `evaluate.py` (precision/recall/F1) |
| `contract-tests/` | Golden tests vs a live gateway - run on every Presidio version bump |
| `presidio-upstream/` | Upstream repo clone (reference only) |
| `docs/` | Deployment, policies, risk register, `PII-Redaction-Platform-Guide.docx` |

## The `/v1` contract in one table

| Endpoint | Purpose |
|---|---|
| `POST /v1/redact` | One call: detect + redact. `text` is a string **or** array (batch) |
| `POST /v1/analyze` | Detection only; returns entity types, offsets, scores |
| `POST /v1/redact-json` | Recursively redact every string value in a JSON payload |
| `POST /v1/redact-image` | Base64 image in → redacted base64 image out |
| `POST /v1/deanonymize` | Reverse `encrypt` operator via keyring `key_ref` |
| `GET /v1/entities`, `/v1/policies`, `/v1/health` | Discovery + health |

Errors are uniform: `{"error": {"code", "message", "correlation_id"}}` and the
`x-correlation-id` response header always echoes back.

## SDK usage

```ts
// TypeScript
import { PresidioClient } from "@yourorg/presidio-client";
const pii = new PresidioClient({ baseUrl: "http://localhost:8080", apiKey: KEY });
const out = await pii.redact({ text: "email me at jane@acme.com", policy: "default" });
```

```python
# Python (or use presidio-analyzer in-process for batch pipelines)
from presidio_client import PresidioClient
out = PresidioClient("http://localhost:8080", api_key=KEY).redact("jane@acme.com")
```

```java
// Java
var pii = new PresidioClient("http://localhost:8080", KEY);
JsonNode out = pii.redact("jane@acme.com", "default");
```

```csharp
// .NET
using var pii = new PresidioClient("http://localhost:8080", KEY);
var out_ = await pii.RedactAsync("jane@acme.com", policy: "default");
```

## Testing

```bash
# gateway unit tests (no Presidio needed - upstream calls are stubbed)
cd gateway && ../.venv/Scripts/python -m pytest tests/ -v

# TypeScript SDK tests (stub server, no gateway needed)
cd sdks/typescript && npm install && npm test

# Python SDK tests
cd sdks/python && ../../.venv/Scripts/python -m pytest tests/ -v

# contract tests - need the full stack running
GATEWAY_API_KEY=<key> ../.venv/Scripts/python -m pytest contract-tests/ -v

# detection quality eval - need analyzer running
.venv/Scripts/python evaluation/evaluate.py --url http://localhost:3001
# ...or through the gateway
.venv/Scripts/python evaluation/evaluate.py --url http://localhost:8080 --api-key <key>
```

See `docs/DEPLOYMENT.md` for production notes and `docs/RISKS.md` for the risk
register and how each identified risk is mitigated.
