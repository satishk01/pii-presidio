/** Public types for the PII Redaction Gateway client. */

export interface PresidioClientOptions {
  baseUrl: string;
  apiKey: string;
  /** ms; default 60000 */
  timeoutMs?: number;
  /** retries on 502/503/504 and network errors; default 2 */
  retries?: number;
  /** override fetch implementation (testing / custom agents) */
  fetchFn?: typeof fetch;
}

export interface AnalyzerResultItem {
  entity_type: string;
  start: number;
  end: number;
  score: number;
  analysis_explanation?: Record<string, unknown> | null;
}

export type OperatorType = "replace" | "redact" | "mask" | "hash" | "encrypt" | "decrypt";

export interface OperatorConfig {
  type: OperatorType;
  new_value?: string;
  masking_char?: string;
  chars_to_mask?: number;
  from_end?: boolean;
  hash_type?: "md5" | "sha256" | "sha512";
  key?: string;
  /** resolves server-side against the gateway keyring */
  key_ref?: string;
}

export interface AnalyzeRequest {
  text: string | string[];
  language?: string;
  policy?: string;
  entities?: string[];
  score_threshold?: number;
  context?: string[];
  allow_list?: string[];
  ad_hoc_recognizers?: Record<string, unknown>[];
  return_decision_process?: boolean;
}

export interface RedactRequest extends AnalyzeRequest {
  operators?: Record<string, OperatorConfig>;
}

export interface RedactResult {
  text: string;
  entities_found: AnalyzerResultItem[];
  items: Record<string, unknown>[];
}

export interface RedactResponse {
  text?: string;
  texts?: string[];
  results: RedactResult[];
}

export interface RedactJsonRequest {
  data: unknown;
  language?: string;
  policy?: string;
  entities?: string[];
  score_threshold?: number;
  operators?: Record<string, OperatorConfig>;
  redact_keys?: boolean;
}

export interface RedactJsonResponse {
  data: unknown;
  strings_scanned: number;
  entities_found: AnalyzerResultItem[];
}

export interface RedactImageResponse {
  image: string;
}

export interface DeanonymizeRequest {
  text: string;
  deanonymizers: Record<string, OperatorConfig>;
  anonymizer_results: Record<string, unknown>[];
}

export interface GatewayErrorBody {
  code: string;
  message: string;
  correlation_id?: string;
}

export class PresidioError extends Error {
  readonly status: number;
  readonly code: string;
  readonly correlationId?: string;

  constructor(status: number, body: GatewayErrorBody | string) {
    if (typeof body === "string") {
      super(body);
      this.code = "http_error";
    } else {
      super(body.message);
      this.code = body.code;
      this.correlationId = body.correlation_id;
    }
    this.name = "PresidioError";
    this.status = status;
  }
}
