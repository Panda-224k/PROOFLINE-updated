from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["SUPPORTED", "MISMATCH", "MISSING", "UNCLEAR"]


class ModelAssessment(BaseModel):
    """What Gemma must return for one requirement. Validated before use."""
    requirement_id: str
    status: Status
    evidence_image_ids: list[str] = Field(default_factory=list)
    observed_value: str | None = None
    confidence: Literal["clear", "uncertain"] = "uncertain"
    observation: str
    explanation: str
    uncertainty_notes: list[str] = Field(default_factory=list)
    suggested_action: str | None = None


class ModelOutput(BaseModel):
    requirements: list[ModelAssessment]
