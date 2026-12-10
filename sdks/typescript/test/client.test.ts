import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer, type Server } from "node:http";
import { PresidioClient } from "../dist/index.js";

interface CapturedRequest {
  path: string;
  headers: Record<string, string | string[] | undefined>;
  body: unknown;
}

async function withStub(
  handler: (req: CapturedRequest) => { status: number; body: unknown },
  fn: (client: PresidioClient, captured: CapturedRequest[]) => Promise<void>,
): Promise<void> {
  const captured: CapturedRequest[] = [];
  const server: Server = createServer((req, res) => {
    const chunks: Buffer[] = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      const capturedReq: CapturedRequest = {
        path: req.url ?? "",
        headers: req.headers,
        body: chunks.length ? JSON.parse(Buffer.concat(chunks).toString()) : undefined,
      };
      captured.push(capturedReq);
      const { status, body } = handler(capturedReq);
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    });
  });
  await new Promise<void>((resolve) => server.listen(0, resolve));
  const port = (server.address() as { port: number }).port;
  const client = new PresidioClient({
    baseUrl: `http://127.0.0.1:${port}`,
    apiKey: "test-key",
    retries: 0,
  });
  try {
    await fn(client, captured);
  } finally {
    server.close();
  }
}

test("redact sends api key and maps response", async () => {
  await withStub(
    (req) => {
      assert.equal(req.path, "/v1/redact");
      assert.equal(req.headers["x-api-key"], "test-key");
      assert.deepEqual((req.body as { text: string }).text, "John went home");
      return {
        status: 200,
        body: {
          text: "<PERSON> went home",
          results: [
            {
              text: "<PERSON> went home",
              entities_found: [
                { entity_type: "PERSON", start: 0, end: 4, score: 0.85 },
              ],
              items: [],
            },
          ],
        },
      };
    },
    async (client) => {
      const res = await client.redact({ text: "John went home" });
      assert.equal(res.text, "<PERSON> went home");
      assert.equal(res.results[0].entities_found[0].entity_type, "PERSON");
    },
  );
});

test("analyze posts to /v1/analyze", async () => {
  await withStub(
    () => ({ status: 200, body: [{ entity_type: "PERSON", start: 0, end: 4, score: 0.9 }] }),
    async (client, captured) => {
      const res = await client.analyze({ text: "John" });
      assert.equal(captured[0].path, "/v1/analyze");
      assert.equal(res[0].entity_type, "PERSON");
    },
  );
});

test("error body maps to PresidioError", async () => {
  await withStub(
    () => ({
      status: 400,
      body: { error: { code: "unknown_policy", message: "unknown policy 'nope'", correlation_id: "cid-1" } },
    }),
    async (client) => {
      await assert.rejects(
        () => client.redact({ text: "x", policy: "nope" }),
        (err) => {
          assert.ok(err instanceof Error);
          const pe = err as { status: number; code: string; correlationId?: string };
          assert.equal(pe.status, 400);
          assert.equal(pe.code, "unknown_policy");
          assert.equal(pe.correlationId, "cid-1");
          return true;
        },
      );
    },
  );
});

test("retries on 503 then succeeds", async () => {
  let attempts = 0;
  const server: Server = createServer((req, res) => {
    attempts++;
    req.resume();
    req.on("end", () => {
      const status = attempts < 3 ? 503 : 200;
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(status === 200 ? { text: "ok", results: [] } : { error: { code: "x", message: "y" } }));
    });
  });
  await new Promise<void>((r) => server.listen(0, r));
  const port = (server.address() as { port: number }).port;
  const client = new PresidioClient({
    baseUrl: `http://127.0.0.1:${port}`,
    apiKey: "k",
    retries: 3,
    timeoutMs: 5000,
  });
  const res = await client.redact({ text: "hi" });
  assert.equal(res.text, "ok");
  assert.equal(attempts, 3);
  server.close();
});
