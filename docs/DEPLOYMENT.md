# Deployment notes

## Local (docker compose) - current target

`docker-compose.yml` runs four containers on a private bridge network:

| Service | Image | Notes |
|---|---|---|
| `gateway` | built from `gateway/Dockerfile` | only published port (`8080`) |
| `presidio-analyzer` | `ghcr.io/data-privacy-stack/presidio-analyzer` | ~1.5 GB image (spaCy `en_core_web_lg` baked in); CPU-bound under load |
| `presidio-anonymizer` | `ghcr.io/data-privacy-stack/presidio-anonymizer` | lightweight |
| `presidio-image-redactor` | `ghcr.io/data-privacy-stack/presidio-image-redactor` | OCR + redaction |

Backends have **no published ports** - PII only transits the internal network.
Set `internal: true` on the `internal` network to fully isolate (no outbound)
if you don't need runtime model downloads.

### Configuration files mounted into containers

- `config/analyzer-conf.yaml` → `ANALYZER_CONF_FILE` (languages, threshold, enhancer)
- `config/nlp-conf.yaml` → `NLP_CONF_FILE` (NLP engine + model + entity mapping)
- `config/policies.yaml` → gateway `POLICIES_FILE`
- `config/keyring.json` → gateway `KEYRING_FILE` (never commit a real keyring)

### Scaling the analyzer

Detection is CPU-bound. Options, in order:
1. Vertical: give the analyzer container more CPUs.
2. Horizontal: `docker compose up -d --scale presidio-analyzer=N` behind a
   round-robin - add a small nginx upstream or just run N compose profiles on
   different ports and point `ANALYZER_URL` at a load balancer.
3. Presidio's built-in multiprocess batching: `N_PROCESS` env on the analyzer
   container parallelizes `/analyze` batch requests.

### Model changes

`en_core_web_lg` is the default. To use a different spaCy model or the
transformers engine, point `NLP_CONF_FILE` at a different conf and use an image
that contains the model (rebuild with the upstream `Dockerfile.transformers`,
or bake a `spacy download` step into a derivative image).

### Auth hardening for anything beyond local dev

- `GATEWAY_API_KEYS`: rotate to real secrets, one per consumer for revocation.
- `ALLOW_INLINE_KEYS=false` + `KEYRING_FILE` mounted from a secrets store so
  encrypt/decrypt keys never appear in request bodies.
- Terminate TLS in front of the gateway (nginx/caddy/ingress) before any
  non-localhost traffic - PII in transit is the whole point of the system.
- `ENABLE_DOCS=false` removes `/docs` and `/openapi.json`.

## Production path (deferred - k8s/Helm)

Upstream ships a Helm chart (`presidio-upstream/docs/samples/deployments/k8s/`).
The compose topology maps 1:1 onto it: gateway Deployment + 3 upstream
Deployments, network policy replacing the compose internal network.
