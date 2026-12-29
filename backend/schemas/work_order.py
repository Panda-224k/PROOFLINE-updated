from pydantic import BaseModel, Field


class RequirementIn(BaseModel):
    description: str = Field(min_length=3, max_length=500)
    expected_value: str = Field(default="", max_length=100)  # printed model / part number
    photo_instruction: str = Field(default="", max_length=300)


class WorkOrderIn(BaseModel):
    job_id: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=3, max_length=200)
    equipment: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    requirements: list[RequirementIn] = Field(min_length=1, max_length=12)
