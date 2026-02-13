"""Pydantic models for MCP tool input validation."""

from pydantic import BaseModel, Field, field_validator

from .protocols import PROTOCOL_NAMES


class SearchInput(BaseModel):
    """Input for general cross-source search."""

    query: str = Field(..., min_length=1, max_length=1000)
    protocol: str | None = Field(None, max_length=50)
    limit: int = Field(default=5, ge=1, le=50)

    @field_validator("protocol")
    @classmethod
    def validate_protocol(cls, v: str | None) -> str | None:
        if v is not None:
            v = v.lower()
            if v not in PROTOCOL_NAMES:
                raise ValueError(
                    f"Unknown protocol '{v}'. Valid: {', '.join(PROTOCOL_NAMES)}"
                )
        return v


class TzipSearchInput(BaseModel):
    """Input for TZIP-specific search."""

    query: str = Field(..., min_length=1, max_length=1000)
    tzip_number: int | None = Field(None, ge=1, le=999)
    limit: int = Field(default=5, ge=1, le=50)


class ProtocolSearchInput(BaseModel):
    """Input for protocol spec search."""

    query: str = Field(..., min_length=1, max_length=1000)
    protocol: str | None = Field(None, max_length=50)
    limit: int = Field(default=5, ge=1, le=50)

    @field_validator("protocol")
    @classmethod
    def validate_protocol(cls, v: str | None) -> str | None:
        if v is not None:
            v = v.lower()
            if v not in PROTOCOL_NAMES:
                raise ValueError(
                    f"Unknown protocol '{v}'. Valid: {', '.join(PROTOCOL_NAMES)}"
                )
        return v


class OctezSearchInput(BaseModel):
    """Input for Octez source code search."""

    query: str = Field(..., min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=50)


class ConstantLookupInput(BaseModel):
    """Input for OCaml constant lookup."""

    constant_name: str = Field(..., pattern=r"^[a-zA-Z_][a-zA-Z0-9_]*$")
    protocol: str | None = Field(None, max_length=50)

    @field_validator("protocol")
    @classmethod
    def validate_protocol(cls, v: str | None) -> str | None:
        if v is not None:
            v = v.lower()
            if v not in PROTOCOL_NAMES:
                raise ValueError(
                    f"Unknown protocol '{v}'. Valid: {', '.join(PROTOCOL_NAMES)}"
                )
        return v


class FunctionAnalysisInput(BaseModel):
    """Input for OCaml function analysis."""

    function_name: str = Field(..., pattern=r"^[a-z_][a-z0-9_]*$")
    protocol: str | None = Field(None, max_length=50)

    @field_validator("protocol")
    @classmethod
    def validate_protocol(cls, v: str | None) -> str | None:
        if v is not None:
            v = v.lower()
            if v not in PROTOCOL_NAMES:
                raise ValueError(
                    f"Unknown protocol '{v}'. Valid: {', '.join(PROTOCOL_NAMES)}"
                )
        return v


class GuidanceInput(BaseModel):
    """Input for expert guidance lookup."""

    topic: str = Field(..., min_length=1, max_length=50)
