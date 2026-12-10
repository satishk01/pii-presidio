import type {
  AnalyzeRequest,
  AnalyzerResultItem,
  DeanonymizeRequest,
  PresidioClientOptions,
  RedactImageResponse,
  RedactJsonRequest,
  RedactJsonResponse,
  RedactRequest,
  RedactResponse,
} from "./types.js";
import { PresidioError } from "./types.js";

export interface RedactImageRequest {
  /** base64-encoded image bytes */
  image: string;
  entities?: string[];
  score_threshold?: number;
  color_fill?: string | number[];
}

/**
 * Client for the PII Redaction Gateway.
 *
 * NOTE on offsets: AnalyzerResultItem.start/end are Python code-point offsets
 * computed server-side. Do NOT use them to slice JS strings (UTF-16) - astral
 * characters will shift offsets. Redaction happens server-side via redact().
 */
export class PresidioClient {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly timeoutMs: number;
  private readonly retries: number;
  private readonly fetchFn: typeof fetch;

  constructor(options: PresidioClientOptions) {
    this.baseUrl = options.baseUrl.replace(/\/+$/, "");
    this.apiKey = options.apiKey;
    this.timeoutMs = options.timeoutMs ?? 60_000;
    this.retries = options.retries ?? 2;
    this.fetchFn = options.fetchFn ?? fetch;
  }

  /** Detect PII entities in text (or a batch of texts). */
  async analyze(req: AnalyzeRequest): Promise<AnalyzerResultItem[] | AnalyzerResultItem[][]> {
    return this.post("/v1/analyze", req);
  }

  /** Analyze + anonymize in one call. */
  async redact(req: RedactRequest): Promise<RedactResponse> {
    return this.post("/v1/redact", req);
  }

  /** Redact every string value in an arbitrary JSON payload. */
  async redactJson(req: RedactJsonRequest): Promise<RedactJsonResponse> {
    return this.post("/v1/redact-json", req);
  }

  /** Redact PII found in an image (base64 in, base64 out). */
  async redactImage(req: RedactImageRequest): Promise<RedactImageResponse> {
    return this.post("/v1/redact-image", req);
  }

  /** Reverse an 'encrypt'-anonymized text back to plaintext. */
  async deanonymize(req: DeanonymizeRequest): Promise<{ text: string; items: unknown[] }> {
    return this.post("/v1/deanonymize", req);
  }

  /** Entities the analyzer can detect for a language. */
  async entities(language = "en"): Promise<string[]> {
    return this.get(`/v1/entities?language=${encodeURIComponent(language)}`);
  }

  /** Available policy profile names on the gateway. */
  async policies(): Promise<string[]> {
    const res = await this.get<{ policies: string[] }>("/v1/policies");
    return res.policies;
  }

  /** Liveness of gateway + all backends (returns status map even when degraded, HTTP 503). */
  async health(): Promise<{ status: string; backends: Record<string, string> }> {
    const resp = await this.fetchFn(this.baseUrl + "/v1/health", {
      method: "GET",
      headers: { "x-api-key": this.apiKey },
    });
    return (await resp.json()) as { status: string; backends: Record<string, string> };
  }

  private async get<T>(path: string): Promise<T> {
    return this.request<T>("GET", path);
  }

  private async post<T>(path: string, body: unknown): Promise<T> {
    return this.request<T>("POST", path, body);
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    let lastError: unknown;
    for (let attempt = 0; attempt <= this.retries; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), this.timeoutMs);
      try {
        const resp = await this.fetchFn(this.baseUrl + path, {
          method,
          headers: {
            "content-type": "application/json",
            "x-api-key": this.apiKey,
          },
          body: body === undefined ? undefined : JSON.stringify(body),
          signal: controller.signal,
        });
        if (resp.status >= 400) {
          const text = await resp.text();
          if ([502, 503, 504].includes(resp.status) && attempt < this.retries) {
            lastError = new PresidioError(resp.status, text);
            await sleep(250 * (attempt + 1));
            continue;
          }
          let parsed: unknown;
          try {
            parsed = JSON.parse(text);
          } catch {
            parsed = undefined;
          }
          const errBody = (parsed as { error?: never })?.error;
          throw new PresidioError(resp.status, errBody ?? text);
        }
        return (await resp.json()) as T;
      } catch (err) {
        lastError = err;
        const retryable =
          err instanceof PresidioError
            ? [502, 503, 504].includes(err.status)
            : true; // network errors / aborts
        if (!retryable || attempt >= this.retries) throw err;
        await sleep(250 * (attempt + 1));
      } finally {
        clearTimeout(timer);
      }
    }
    throw lastError;
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
