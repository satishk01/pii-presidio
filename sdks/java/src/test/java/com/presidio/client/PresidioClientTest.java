package com.presidio.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class PresidioClientTest {

    private HttpServer stub(int status, String body, AtomicReference<String> capturedPath,
                          AtomicReference<String> capturedKey, AtomicReference<String> capturedBody) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress(0), 0);
        server.createContext("/", ex -> {
            capturedPath.set(ex.getRequestURI().getPath());
            capturedKey.set(ex.getRequestHeaders().getFirst("x-api-key"));
            capturedBody.set(new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] out = body.getBytes(StandardCharsets.UTF_8);
            ex.getResponseHeaders().set("content-type", "application/json");
            ex.sendResponseHeaders(status, out.length);
            try (OutputStream os = ex.getResponseBody()) {
                os.write(out);
            }
        });
        server.start();
        return server;
    }

    @Test
    void redactMapsResponseAndSendsKey() throws Exception {
        AtomicReference<String> path = new AtomicReference<>();
        AtomicReference<String> key = new AtomicReference<>();
        AtomicReference<String> body = new AtomicReference<>();
        HttpServer server = stub(200,
                "{\"text\":\"<PERSON> went home\",\"results\":[{\"text\":\"<PERSON> went home\"," +
                        "\"entities_found\":[{\"entity_type\":\"PERSON\",\"start\":0,\"end\":4,\"score\":0.9}],\"items\":[]}]}",
                path, key, body);
        int port = server.getAddress().getPort();
        try {
            PresidioClient client = new PresidioClient("http://127.0.0.1:" + port, "test-key");
            JsonNode res = client.redact("John went home");
            assertEquals("<PERSON> went home", res.get("text").asText());
            assertEquals("PERSON", res.get("results").get(0).get("entities_found").get(0).get("entity_type").asText());
            assertEquals("/v1/redact", path.get());
            assertEquals("test-key", key.get());
            assertTrue(body.get().contains("John went home"));
        } finally {
            server.stop(0);
        }
    }

    @Test
    void errorBodyMapsToPresidioException() throws Exception {
        HttpServer server = stub(400,
                "{\"error\":{\"code\":\"unknown_policy\",\"message\":\"unknown policy\",\"correlation_id\":\"c-1\"}}",
                new AtomicReference<>(), new AtomicReference<>(), new AtomicReference<>());
        int port = server.getAddress().getPort();
        try {
            PresidioClient client = new PresidioClient("http://127.0.0.1:" + port, "k");
            PresidioException ex = assertThrows(PresidioException.class,
                    () -> client.redact("x", "nope"));
            assertEquals(400, ex.getStatus());
            assertEquals("unknown_policy", ex.getCode());
            assertEquals("c-1", ex.getCorrelationId());
        } finally {
            server.stop(0);
        }
    }

    @Test
    void retriesOn503ThenSucceeds() throws Exception {
        AtomicInteger attempts = new AtomicInteger();
        HttpServer server = HttpServer.create(new InetSocketAddress(0), 0);
        server.createContext("/", ex -> {
            int n = attempts.incrementAndGet();
            ex.getRequestBody().readAllBytes();
            String payload = n < 3
                    ? "{\"error\":{\"code\":\"x\",\"message\":\"y\"}}"
                    : "{\"text\":\"ok\",\"results\":[]}";
            byte[] out = payload.getBytes(StandardCharsets.UTF_8);
            ex.getResponseHeaders().set("content-type", "application/json");
            ex.sendResponseHeaders(n < 3 ? 503 : 200, out.length);
            try (OutputStream os = ex.getResponseBody()) {
                os.write(out);
            }
        });
        server.start();
        int port = server.getAddress().getPort();
        try {
            PresidioClient client = new PresidioClient("http://127.0.0.1:" + port, "k");
            JsonNode res = client.redact("hi");
            assertEquals("ok", res.get("text").asText());
            assertEquals(3, attempts.get());
        } finally {
            server.stop(0);
        }
    }

    @Test
    void operatorConfigSerializes() {
        Map<String, Object> m = OperatorConfig.encryptRef("default").toMap();
        assertEquals("encrypt", m.get("type"));
        assertEquals("default", m.get("key_ref"));
    }
}
