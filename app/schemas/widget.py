from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WidgetField(BaseModel):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    label: str = Field(min_length=1, max_length=80)
    type: Literal["text", "email", "textarea"]
    required: bool = True

    model_config = ConfigDict(extra="forbid")


class WidgetCreate(BaseModel):
    type: Literal["signup", "contact"]
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    button_text: str = Field(min_length=1, max_length=40)
    fields: list[WidgetField] = Field(min_length=1, max_length=10)
    display_options: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="forbid")

    @field_validator("display_options")
    @classmethod
    def display_options_limited(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 20:
            raise ValueError("display_options has too many entries")
        return value


class WidgetUpdate(WidgetCreate):
    pass

