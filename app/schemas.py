"""Pydantic schemas for request and response validation."""

# pylint: disable=missing-class-docstring

from pydantic import BaseModel, EmailStr, ConfigDict, Field


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str | None
    owner_id: int

    model_config = ConfigDict(from_attributes=True)


class SequenceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    sequence: str = Field(min_length=1)
    project_id: int


class SequenceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    sequence: str | None = Field(default=None, min_length=1)
    project_id: int | None = None


class SequenceOut(BaseModel):
    id: int
    name: str
    sequence: str
    project_id: int
    owner_id: int

    model_config = ConfigDict(from_attributes=True)


class SequenceAnalysisOut(BaseModel):
    original_sequence: str
    cleaned_sequence: str
    length: int
    gc_content: float
    complement: str
    reverse_complement: str
    rna_transcript: str
