# @yourorg/presidio-client

TypeScript/Node.js client for the PII Redaction Gateway. Zero runtime
dependencies, `fetch`-based, works on Node 18+ and in browsers.

```ts
import { PresidioClient } from "@yourorg/presidio-client";

const pii = new PresidioClient({
  baseUrl: "http://localhost:8080",
  apiKey: process.env.PRESIDIO_API_KEY!,
});

// one call: detect + redact
const out = await pii.redact({ text: "John Smith, john@acme.com" });
console.log(out.text); // "<PERSON>, <EMAIL_ADDRESS>"

// batch
const batch = await pii.redact({ text: ["a@b.com", "no pii"] });
console.log(batch.texts);

// JSON payloads - every string value is scanned + redacted
const rec = await pii.redactJson({ data: { user: { email: "a@b.com" } } });

// choose a server-side policy profile
await pii.redact({ text: "SSN 449-72-1936", policy: "strict" });

// reversible: encrypt, then deanonymize later with a server-side key reference
const enc = await pii.redact({
  text: "SSN 449-72-1936",
  operators: { US_SSN: { type: "encrypt", key_ref: "default" } },
});
const dec = await pii.deanonymize({
  text: enc.text!,
  deanonymizers: { US_SSN: { type: "decrypt", key_ref: "default" } },
  anonymizer_results: enc.results[0].items,
});
```

Errors: `PresidioError` with `status`, `code`, `correlationId`.

**Offsets caveat:** `entities_found[].start/end` are Python code-point offsets.
Never slice JS strings with them - always use `redact*()` so the server does
the cutting.
