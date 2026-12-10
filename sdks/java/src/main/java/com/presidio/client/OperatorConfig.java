package com.presidio.client;

import java.util.LinkedHashMap;
import java.util.Map;

/** Anonymizer/deanonymizer operator config (replace|redact|mask|hash|encrypt|decrypt). */
public final class OperatorConfig {

    private final Map<String, Object> params = new LinkedHashMap<>();

    private OperatorConfig(String type) {
        params.put("type", type);
    }

    public static OperatorConfig replace(String newValue) {
        return new OperatorConfig("replace").set("new_value", newValue);
    }

    public static OperatorConfig redact() {
        return new OperatorConfig("redact");
    }

    public static OperatorConfig mask(String maskingChar, int charsToMask, boolean fromEnd) {
        return new OperatorConfig("mask")
                .set("masking_char", maskingChar)
                .set("chars_to_mask", charsToMask)
                .set("from_end", fromEnd);
    }

    public static OperatorConfig hash(String hashType) {
        return new OperatorConfig("hash").set("hash_type", hashType);
    }

    /** Inline key - only allowed when the gateway has ALLOW_INLINE_KEYS=true. */
    public static OperatorConfig encrypt(String key) {
        return new OperatorConfig("encrypt").set("key", key);
    }

    /** Preferred: resolves the key server-side against the gateway keyring. */
    public static OperatorConfig encryptRef(String keyRef) {
        return new OperatorConfig("encrypt").set("key_ref", keyRef);
    }

    public static OperatorConfig decryptRef(String keyRef) {
        return new OperatorConfig("decrypt").set("key_ref", keyRef);
    }

    public OperatorConfig set(String name, Object value) {
        params.put(name, value);
        return this;
    }

    public Map<String, Object> toMap() {
        return params;
    }
}
