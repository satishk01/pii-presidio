"""Request/response models for the gateway's /v1 contract.

These are the public, versioned contract consumed by all SDKs. They are kept
deliberately close to Presidio's upstream shapes, but the gateway owns the
contract so upstream schema changes can be absorbed here.
"""

from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


class AnalyzerResultItem(BaseModel):
    entity_type: str
    start: int
    end: int
    score: float
    analysis_explanation: Optional[Dict[str, Any]] = None


class AnalyzeRequest(BaseModel):
    text: Union[str, List[str]]
    language: Optional[str] = None
    policy: Optional[str] = None
    entities: Optional[List[str]] = None
    score_threshold: Optional[float] = None
    correlation_id: Optional[str] = None
    return_decision_process: Optional[bool] = None
    context: Optional[List[str]] = None
    allow_list: Optional[List[str]] = None
    allow_list_match: Optional[str] = None
    regex_flags: Optional[int] = None
    ad_hoc_recognizers: Optional[List[Dict[str, Any]]] = None


class OperatorConfig(BaseModel):
    """Anonymizer operator config. `key_ref` resolves server-side via keyring."""

    type: str
    new_value: Optional[str] = None
    masking_char: Optional[str] = None
    chars_to_mask: Optional[int] = None
    from_end: Optional[bool] = None
    hash_type: Optional[str] = None
    key: Optional[str] = None
    key_ref: Optional[str] = None


class RedactRequest(BaseModel):
    text: Union[str, List[str]]
    language: Optional[str] = None
    policy: Optional[str] = None
    entities: Optional[List[str]] = None
    score_threshold: Optional[float] = None
    operators: Optional[Dict[str, OperatorConfig]] = None
    context: Optional[List[str]] = None
    allow_list: Optional[List[str]] = None
    ad_hoc_recognizers: Optional[List[Dict[str, Any]]] = None


class RedactResult(BaseModel):
    text: str
    entities_found: List[AnalyzerResultItem]
    items: List[Dict[str, Any]] = Field(default_factory=list)


class RedactResponse(BaseModel):
    text: Optional[str] = None
    texts: Optional[List[str]] = None
    results: List[RedactResult]


class RedactJsonRequest(BaseModel):
    data: Any
    language: Optional[str] = None
    policy: Optional[str] = None
    entities: Optional[List[str]] = None
    score_threshold: Optional[float] = None
    operators: Optional[Dict[str, OperatorConfig]] = None
    redact_keys: bool = False
    context: Optional[List[str]] = None
    allow_list: Optional[List[str]] = None


class RedactJsonResponse(BaseModel):
    data: Any
    strings_scanned: int
    entities_found: List[AnalyzerResultItem]


class RedactImageRequest(BaseModel):
    image: str = Field(description="Base64-encoded image bytes")
    entities: Optional[List[str]] = None
    score_threshold: Optional[float] = None
    color_fill: Optional[Union[str, List[int]]] = None


class RedactImageResponse(BaseModel):
    image: str


class DeanonymizeRequest(BaseModel):
    text: str
    deanonymizers: Dict[str, OperatorConfig]
    anonymizer_results: List[Dict[str, Any]]


class ErrorBody(BaseModel):
    code: str
    message: str
    correlation_id: Optional[str] = None


class ErrorResponse(BaseModel):
    error: ErrorBody
