"""Python client for the PII Redaction Gateway.

For in-process usage without a server, use the upstream packages directly
(presidio-analyzer / presidio-anonymizer / presidio-structured).
"""

from .client import AsyncPresidioClient, PresidioClient
from .errors import PresidioError
from .models import (
    AnalyzerResultItem,
    OperatorConfig,
    RedactResponse,
    RedactResult,
)

__all__ = [
    "PresidioClient",
    "AsyncPresidioClient",
    "PresidioError",
    "AnalyzerResultItem",
    "OperatorConfig",
    "RedactResponse",
    "RedactResult",
]

__version__ = "1.0.0"
