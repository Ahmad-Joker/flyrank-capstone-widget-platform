from typing import TypedDict


class SubmissionRecord(TypedDict):
    id: int
    widget_id: int
    tenant_id: str
    payload: dict
    ip_address: str | None
    country: str | None
    city: str | None
    user_agent: str | None

