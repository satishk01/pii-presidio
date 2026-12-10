/**
 * TypeScript/Node demo for the PII Redaction Gateway.
 *
 * Prereq: build the SDK once ->  cd ../../sdks/typescript && npm install && npm run build
 * Run (Node 22.18+ runs .ts natively):
 *   GATEWAY_URL=http://<ec2-ip>:8080 GATEWAY_API_KEY=<key> node sample.ts
 */

import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { PresidioClient } from "../../sdks/typescript/dist/index.js";

const here = dirname(fileURLToPath(import.meta.url));
const DATA = JSON.parse(readFileSync(join(here, "../data/demo-payloads.json"), "utf-8"));

const GATEWAY_URL = process.env.GATEWAY_URL ?? "http://localhost:8080";
const API_KEY = process.env.GATEWAY_API_KEY ?? "dev-local-key-change-me";

const banner = (t: string) => console.log(`\n${"=".repeat(60)}\n  ${t}\n${"=".repeat(60)}`);

const pii = new PresidioClient({ baseUrl: GATEWAY_URL, apiKey: API_KEY });

banner("1. Health check");
console.log(JSON.stringify(await pii.health(), null, 2));

banner("2. Available policy profiles");
console.log((await pii.policies()).join(", "));

banner("3. Redact a single text");
const out = await pii.redact({ text: DATA.single_text });
console.log("IN :", DATA.single_text);
console.log("OUT:", out.text);
console.log("found:", out.results[0].entities_found.map((e) => e.entity_type));

banner("4. Redact a batch of texts");
const batch = await pii.redact({ text: DATA.batch_texts });
DATA.batch_texts.forEach((o: string, i: number) =>
  console.log(`  ${JSON.stringify(o)}\n    -> ${JSON.stringify(batch.texts?.[i])}`));

banner("5. Redact a JSON payload (recursive)");
const rec = await pii.redactJson({ data: DATA.json_payload });
console.log("IN :", JSON.stringify(DATA.json_payload));
console.log("OUT:", JSON.stringify(rec.data));
console.log(`strings scanned: ${rec.strings_scanned}`);

banner("6. Strict policy (max recall)");
const strict = await pii.redact({ text: "Q3 review on Friday for John Smith", policy: "strict" });
console.log("OUT:", strict.text);

banner("7. Reversible encryption (encrypt -> deanonymize)");
const enc = await pii.redact({
  text: DATA.encrypt_text,
  entities: ["US_SSN", "CREDIT_CARD"],
  operators: { DEFAULT: { type: "encrypt", key_ref: "default" } },
});
console.log("encrypted:", enc.text);
const dec = await pii.deanonymize({
  text: enc.text!,
  deanonymizers: { DEFAULT: { type: "decrypt", key_ref: "default" } },
  anonymizer_results: enc.results[0].items,
});
console.log("decrypted:", dec.text);

banner("8. Redact an image (PII text inside a PNG)");
const b64 = readFileSync(join(here, "../data/pii-sample.png")).toString("base64");
try {
  const img = await pii.redactImage({ image: b64 });
  const outPath = join(here, "redacted-image.png");
  writeFileSync(outPath, Buffer.from(img.image, "base64"));
  console.log(`redacted image written to ${outPath}`);
} catch (e) {
  const err = e as { status?: number; code?: string };
  console.log(`image redactor unavailable (${err.status} ${err.code})`);
}

banner("9. Error handling demo");
try {
  await pii.redact({ text: "x", policy: "does-not-exist" });
} catch (e) {
  const err = e as { status: number; code: string; correlationId?: string };
  console.log(`caught PresidioError: status=${err.status} code=${err.code} correlation_id=${err.correlationId}`);
}

console.log("\nDemo complete.");
