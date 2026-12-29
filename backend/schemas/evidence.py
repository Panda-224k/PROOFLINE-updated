from typing import Literal

from pydantic import BaseModel, Field


class ReviewIn(BaseModel):
    decision: Literal["APPROVED", "RETURN_FOR_EVIDENCE", "REJECTED"]
    reviewer: str = Field(min_length=2, max_length=100)
    comment: str = Field(default="", max_length=2000)
