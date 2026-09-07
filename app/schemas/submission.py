from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, TypeAdapter, field_validator


email_adapter = TypeAdapter(EmailStr)


class PublicSubmission(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="forbid")

    @field_validator("payload")
    @classmethod
    def payload_limited(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 10:
            raise ValueError("Too many submitted fields")
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > 40:
                raise ValueError("Invalid field name")
            if not isinstance(item, str):
                raise ValueError("Submitted values must be strings")
            if len(item) > 1000:
                raise ValueError("Submitted value too long")
        if "email" in value:
            email_adapter.validate_python(value["email"])
        return value
