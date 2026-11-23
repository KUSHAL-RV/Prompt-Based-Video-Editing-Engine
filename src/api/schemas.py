from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ErrorDetails(BaseModel):
    code: str
    message: str
    retryable: bool = False
    details: Dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    error: ErrorDetails


class InstructionResult(BaseModel):
    status: Literal["applied", "needs_clarification", "rejected"]
    operations: List[Dict[str, Any]] = Field(default_factory=list)
    summary: str = ""
    question: Optional[str] = None
    options: Optional[List[str]] = None
    reason: Optional[str] = None
    timeline_hash: Optional[str] = None
    duration_s: Optional[float] = None
    time_policy_used: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)

