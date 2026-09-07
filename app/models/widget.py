from typing import Literal, TypedDict


class WidgetRecord(TypedDict):
    id: int
    public_id: str
    tenant_id: str
    type: Literal["signup", "contact"]
    title: str
    description: str
    button_text: str
    fields: list[dict]
    display_options: dict

