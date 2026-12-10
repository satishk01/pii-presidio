# presidio-client (Java)

Java client for the PII Redaction Gateway. `java.net.http` + Jackson, Java 11+.

```java
import com.presidio.client.PresidioClient;
import com.presidio.client.OperatorConfig;
import com.fasterxml.jackson.databind.JsonNode;

try (var pii = new PresidioClient("http://localhost:8080", API_KEY)) {

    // one call: detect + redact
    JsonNode out = pii.redact("John Smith, john@acme.com");
    System.out.println(out.get("text").asText()); // "<PERSON>, <EMAIL_ADDRESS>"

    // batch
    JsonNode batch = pii.redact(List.of("a@b.com", "no pii"), "default", null);

    // policy profile + custom operators
    JsonNode enc = pii.redact("SSN 449-72-1936", "reversible",
        Map.of("US_SSN", OperatorConfig.encryptRef("default")));

    // JSON payloads
    JsonNode rec = pii.redactJson(Map.of("user", Map.of("email", "a@b.com")),
                                  "default", false);
}
```

Errors: `PresidioException` with `getStatus()`, `getCode()`, `getCorrelationId()`.

**Offsets caveat:** analyzer `start`/`end` are Python code-point offsets - do
not slice Java strings with them; use `redact*()` so the server does the work.

Build/test: `mvn package` / `mvn test` (JUnit 5 + `com.sun.net.httpserver` stub).
