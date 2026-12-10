from typing import Optional


class PresidioError(Exception):
    """Error returned by the gateway or raised on transport failure."""

    def __init__(
        self,
        message: str,
        status: int = 0,
        code: str = "http_error",
        correlation_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.correlation_id = correlation_id

    @classmethod
    def from_response(cls, status: int, payload) -> "PresidioError":
        if isinstance(payload, dict) and "error" in payload:
            err = payload["error"]
            return cls(
                message=err.get("message", "unknown error"),
                status=status,
                code=err.get("code", "http_error"),
                correlation_id=err.get("correlation_id"),
            )
        return cls(message=str(payload)[:500], status=status)
