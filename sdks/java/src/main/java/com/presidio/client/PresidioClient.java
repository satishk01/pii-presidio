package com.presidio.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/**
 * Client for the PII Redaction Gateway.
 *
 * NOTE on offsets: analyzer result start/end are Python code-point offsets
 * computed server-side. Do NOT use them to slice Java Strings (UTF-16) -
 * redaction always happens on the server via redact().
 */
public class PresidioClient implements AutoCloseable {

    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final int[] RETRYABLE = {502, 503, 504};

    private final HttpClient http;
    private final String baseUrl;
    private final String apiKey;
    private final Duration timeout;
    private final int retries;

    public PresidioClient(String baseUrl, String apiKey) {
        this(baseUrl, apiKey, Duration.ofSeconds(60), 2);
    }

    public PresidioClient(String baseUrl, String apiKey, Duration timeout, int retries) {
        this.baseUrl = baseUrl.replaceAll("/+$", "");
        this.apiKey = apiKey;
        this.timeout = timeout;
        this.retries = retries;
        // Force HTTP/1.1 - the gateway is an HTTP/1.1 service (uvicorn/h11)
        this.http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(10))
                .build();
    }

    /** Detect PII entities in text. Pass a JSON array string for batch. */
    public JsonNode analyze(String text) {
        ObjectNode body = MAPPER.createObjectNode().put("text", text);
        return post("/v1/analyze", body);
    }

    public JsonNode analyze(String text, String policy) {
        ObjectNode body = MAPPER.createObjectNode().put("text", text).put("policy", policy);
        return post("/v1/analyze", body);
    }

    public JsonNode analyze(List<String> texts) {
        ObjectNode body = MAPPER.createObjectNode();
        body.putPOJO("text", texts);
        return post("/v1/analyze", body);
    }

    /** Analyze + anonymize in one call. Returns {text|texts, results[]}. */
    public JsonNode redact(String text) {
        return redact(text, null, null);
    }

    public JsonNode redact(String text, String policy) {
        return redact(text, policy, null);
    }

    public JsonNode redact(String text, String policy, Map<String, OperatorConfig> operators) {
        ObjectNode body = MAPPER.createObjectNode().put("text", text);
        if (policy != null) {
            body.put("policy", policy);
        }
        if (operators != null) {
            ObjectNode ops = body.putObject("operators");
            operators.forEach((k, v) -> ops.putPOJO(k, v.toMap()));
        }
        return post("/v1/redact", body);
    }

    public JsonNode redact(List<String> texts, String policy, Map<String, OperatorConfig> operators) {
        ObjectNode body = MAPPER.createObjectNode();
        body.putPOJO("text", texts);
        if (policy != null) {
            body.put("policy", policy);
        }
        if (operators != null) {
            ObjectNode ops = body.putObject("operators");
            operators.forEach((k, v) -> ops.putPOJO(k, v.toMap()));
        }
        return post("/v1/redact", body);
    }

    /** Redact every string value in an arbitrary JSON-serializable payload. */
    public JsonNode redactJson(Object data, String policy, boolean redactKeys) {
        ObjectNode body = MAPPER.createObjectNode();
        body.putPOJO("data", data);
        if (policy != null) {
            body.put("policy", policy);
        }
        body.put("redact_keys", redactKeys);
        return post("/v1/redact-json", body);
    }

    /** Redact PII found in an image (base64 in, base64 out). */
    public String redactImage(String imageBase64, List<String> entities) {
        ObjectNode body = MAPPER.createObjectNode().put("image", imageBase64);
        if (entities != null) {
            body.putPOJO("analyzer_entities", entities);
        }
        return post("/v1/redact-image", body).get("image").asText();
    }

    /** Reverse an 'encrypt'-anonymized text back to plaintext. */
    public JsonNode deanonymize(String text, Map<String, OperatorConfig> deanonymizers,
                                JsonNode anonymizerResults) {
        ObjectNode body = MAPPER.createObjectNode().put("text", text);
        ObjectNode ops = body.putObject("deanonymizers");
        deanonymizers.forEach((k, v) -> ops.putPOJO(k, v.toMap()));
        body.set("anonymizer_results", anonymizerResults);
        return post("/v1/deanonymize", body);
    }

    /** Entities the analyzer can detect for a language. */
    public JsonNode entities(String language) {
        return get("/v1/entities?language=" + language);
    }

    /** Available policy profile names on the gateway. */
    public JsonNode policies() {
        return get("/v1/policies");
    }

    /** Liveness of gateway + all backends (returns status map even when degraded, HTTP 503). */
    public JsonNode health() {
        try {
            HttpRequest req = HttpRequest.newBuilder()
                    .uri(URI.create(baseUrl + "/v1/health"))
                    .timeout(timeout)
                    .header("x-api-key", apiKey)
                    .GET()
                    .build();
            HttpResponse<String> resp =
                    http.send(req, HttpResponse.BodyHandlers.ofString());
            return MAPPER.readTree(resp.body());
        } catch (IOException e) {
            throw new PresidioException(0, "transport_error", e.getMessage(), null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new PresidioException(0, "interrupted", e.getMessage(), null);
        }
    }

    private JsonNode get(String path) {
        return request("GET", path, null);
    }

    private JsonNode post(String path, JsonNode body) {
        return request("POST", path, body);
    }

    private JsonNode request(String method, String path, JsonNode body) {
        RuntimeException lastError = null;
        for (int attempt = 0; attempt <= retries; attempt++) {
            try {
                HttpRequest.Builder b = HttpRequest.newBuilder()
                        .uri(URI.create(baseUrl + path))
                        .timeout(timeout)
                        .header("x-api-key", apiKey)
                        .header("content-type", "application/json");
                if (body == null) {
                    b.GET();
                } else {
                    b.POST(HttpRequest.BodyPublishers.ofString(MAPPER.writeValueAsString(body)));
                }
                HttpResponse<String> resp = http.send(b.build(), HttpResponse.BodyHandlers.ofString());
                if (isRetryable(resp.statusCode()) && attempt < retries) {
                    sleep(250L * (attempt + 1));
                    continue;
                }
                if (resp.statusCode() >= 400) {
                    throw toException(resp.statusCode(), resp.body());
                }
                return MAPPER.readTree(resp.body());
            } catch (IOException e) {
                lastError = new PresidioException(0, "transport_error", e.getMessage(), null);
                if (attempt >= retries) {
                    throw lastError;
                }
                sleep(250L * (attempt + 1));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new PresidioException(0, "interrupted", e.getMessage(), null);
            }
        }
        throw lastError != null ? lastError : new PresidioException(0, "unknown", "request failed", null);
    }

    private static PresidioException toException(int status, String bodyText) {
        try {
            JsonNode error = MAPPER.readTree(bodyText).path("error");
            if (error.isObject()) {
                return new PresidioException(
                        status,
                        error.path("code").asText("http_error"),
                        error.path("message").asText(""),
                        error.path("correlation_id").isNull() ? null : error.path("correlation_id").asText());
            }
        } catch (Exception ignored) {
            // fall through to generic
        }
        return new PresidioException(status, "http_error", bodyText, null);
    }

    private static boolean isRetryable(int status) {
        for (int s : RETRYABLE) {
            if (s == status) {
                return true;
            }
        }
        return false;
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    @Override
    public void close() {
        // java.net.http.HttpClient is GC-managed; nothing to release.
    }
}
