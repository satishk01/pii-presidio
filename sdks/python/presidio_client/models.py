from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class AnalyzerResultItem(BaseModel):
    entity_type: str
    start: int
    end: int
    score: float
    analysis_explanation: Optional[Dict[str, Any]] = None


class OperatorConfig(BaseModel):
    type: str
    new_value: Optional[str] = None
    masking_char: Optional[str] = None
    chars_to_mask: Optional[int] = None
    from_end: Optional[bool] = None
    hash_type: Optional[str] = None
    key: Optional[str] = None
    key_ref: Optional[str] = None


class RedactResult(BaseModel):
    text: str
    entities_found: List[AnalyzerResultItem]
    items: List[Dict[str, Any]] = []


class RedactResponse(BaseModel):
    text: Optional[str] = None
    texts: Optional[List[str]] = None
    results: List[RedactResult] = []


class RedactJsonResponse(BaseModel):
    data: Any
    strings_scanned: int
    entities_found: List[AnalyzerResultItem]
