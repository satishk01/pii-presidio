import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.presidio.client.OperatorConfig;
import com.presidio.client.PresidioClient;
import com.presidio.client.PresidioException;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.Map;

/**
 * Java demo for the PII Redaction Gateway.
 *
 * Run via ./run.sh (compiles the SDK + this file, downloads Jackson if needed).
 */
public class Sample {

    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final String GATEWAY_URL =
            System.getenv().getOrDefault("GATEWAY_URL", "http://localhost:8080");
    private static final String API_KEY =
            System.getenv().getOrDefault("GATEWAY_API_KEY", "dev-local-key-change-me");

    public static void main(String[] args) throws Exception {
        JsonNode data = MAPPER.readTree(
                Files.readString(Path.of("../data/demo-payloads.json")));

        PresidioClient pii = new PresidioClient(GATEWAY_URL, API_KEY);

        banner("1. Health check");
        System.out.println(pii.health().toPrettyString());

        banner("2. Available policy profiles");
        System.out.println(pii.policies());

        banner("3. Redact a single text");
        String single = data.get("single_text").asText();
        JsonNode out = pii.redact(single);
        System.out.println("IN : " + single);
        System.out.println("OUT: " + out.get("text").asText());
        for (JsonNode e : out.get("results").get(0).get("entities_found")) {
            System.out.println("found: " + e.get("entity_type").asText());
        }

        banner("4. Redact a batch of texts");
        java.util.List<String> batch = new java.util.ArrayList<>();
        data.get("batch_texts").forEach(t -> batch.add(t.asText()));
        JsonNode batchOut = pii.redact(batch, "default", null);
        for (int i = 0; i < batch.size(); i++) {
            System.out.println("  " + batch.get(i));
            System.out.println("    -> " + batchOut.get("texts").get(i).asText());
        }

        banner("5. Redact a JSON payload (recursive)");
        Object payload = MAPPER.treeToValue(data.get("json_payload"), Object.class);
        JsonNode rec = pii.redactJson(payload, "default", false);
        System.out.println("OUT: " + rec.get("data"));
        System.out.println("strings scanned: " + rec.get("strings_scanned"));

        banner("6. Strict policy (max recall)");
        System.out.println("OUT: " + pii.redact("Q3 review on Friday for John Smith", "strict")
                .get("text").asText());

        banner("7. Reversible encryption (encrypt -> deanonymize)");
        JsonNode enc = pii.redact(data.get("encrypt_text").asText(), "reversible",
                Map.of("DEFAULT", OperatorConfig.encryptRef("default")));
        System.out.println("encrypted: " + enc.get("text").asText());
        JsonNode dec = pii.deanonymize(
                enc.get("text").asText(),
                Map.of("DEFAULT", OperatorConfig.decryptRef("default")),
                enc.get("results").get(0).get("items"));
        System.out.println("decrypted: " + dec.get("text").asText());

        banner("8. Redact an image (PII text inside a PNG)");
        try {
            String b64 = Base64.getEncoder()
                    .encodeToString(Files.readAllBytes(Path.of("../data/pii-sample.png")));
            String redacted = pii.redactImage(b64, null);
            Files.write(Path.of("redacted-image.png"),
                    Base64.getDecoder().decode(redacted));
            System.out.println("redacted image written to redacted-image.png");
        } catch (PresidioException e) {
            System.out.println("image redactor unavailable (" + e.getStatus()
                    + " " + e.getCode() + ")");
        }

        banner("9. Error handling demo");
        try {
            pii.redact("x", "does-not-exist");
        } catch (PresidioException e) {
            System.out.println("caught PresidioException: status=" + e.getStatus()
                    + " code=" + e.getCode() + " correlation_id=" + e.getCorrelationId());
        }

        System.out.println("\nDemo complete.");
    }

    private static void banner(String title) {
        System.out.println("\n" + "=".repeat(60) + "\n  " + title + "\n" + "=".repeat(60));
    }
}
