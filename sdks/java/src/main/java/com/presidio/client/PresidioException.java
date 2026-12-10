package com.presidio.client;

/** Error returned by the gateway or raised on transport failure. */
public class PresidioException extends RuntimeException {

    private final int status;
    private final String code;
    private final String correlationId;

    public PresidioException(int status, String code, String message, String correlationId) {
        super(message);
        this.status = status;
        this.code = code;
        this.correlationId = correlationId;
    }

    public int getStatus() {
        return status;
    }

    public String getCode() {
        return code;
    }

    public String getCorrelationId() {
        return correlationId;
    }
}
