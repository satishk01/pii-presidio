# Demo samples

Four runnable demos, one per language. All exercise the same flow against the
gateway and print identical output:

1. health check · 2. list policies · 3. redact a text · 4. redact a batch
5. redact a JSON payload · 6. strict policy · 7. encrypt→deanonymize roundtrip
8. image redaction · 9. error handling

Shared inputs live in `data/demo-payloads.json` (so every language shows the
same before/after) and `data/pii-sample.png` (an image containing PII text for
the image-redaction step).

## Prerequisites per language

| Sample | Requires | Run |
|---|---|---|
| `python/sample.py` | Python 3.10+ (SDK auto-loaded from repo path, no install) | `python sample.py` |
| `typescript/sample.ts` | Node 22.18+ (runs .ts natively); SDK built once: `cd ../../sdks/typescript && npm install && npm run build` | `node sample.ts` |
| `java/` | JDK 11+ | `./run.sh` (compiles SDK + sample, downloads Jackson) |
| `dotnet/` | .NET 8 SDK | `dotnet run` |

## Environment

```bash
export GATEWAY_URL=http://<ec2-ip>:8080        # default http://localhost:8080
export GATEWAY_API_KEY=<key from .env>         # default dev-local-key-change-me
```

Expected output for step 3 (all four languages):

```
IN : Hi, I'm Priya Raman. You can reach me at priya.raman@acme-corp.com or +1-202-555-0173. My SSN is 449-72-1936 and my card is 4111 1111 1111 1111.
OUT: Hi, I'm <PERSON>. You can reach me at <EMAIL_ADDRESS> or <PHONE_NUMBER>. My SSN is <US_SSN> and my card is <CREDIT_CARD>.
```
