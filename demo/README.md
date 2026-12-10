# Demo Runbooks — pick one and go

Each folder contains **two files** for one demo path: a Word guide to read and a
`run-demo.sh` script to execute. Nothing else is needed — each guide assumes only
that the Docker stack is up (`docker compose up -d`).

| Path | Guide | Script | What you need |
|---|---|---|---|
| `curl/` | `Curl-Demo-Guide.docx` | `run-demo.sh` | curl + jq only |
| `python/` | `Python-Demo-Guide.docx` | `run-demo.sh` | Python 3 (script installs a venv) |
| `typescript/` | `TypeScript-Demo-Guide.docx` | `run-demo.sh` | Node 22.18+ (script installs via NodeSource) |
| `java/` | `Java-Demo-Guide.docx` | `run-demo.sh` | JDK 11+ (script installs OpenJDK 17) |
| `dotnet/` | `DotNet-Demo-Guide.docx` | `run-demo.sh` | .NET SDK 8 (script installs it) |

## Quick use

```bash
export GATEWAY_URL=http://<ec2-ip>:8080      # or leave default localhost:8080
export GATEWAY_API_KEY=<value of GATEWAY_API_KEYS in .env>

cd demo/<pick-one>/
chmod +x run-demo.sh
./run-demo.sh
```

Every script prints the same 9-step demo output (health, policies, single/batch
redact, JSON, strict policy, encrypt→decrypt, image, auth check) so results are
directly comparable across languages.

Prefer zero installs? The **browser demo** at `http://<host>:8080/` covers the
same flows with no toolchain at all.

Regenerate the .docx guides after edits:

```bash
../.venv/Scripts/python ../docs/generate-demo-guides.py   # from demo/
# or
python docs/generate-demo-guides.py                        # from repo root
```
