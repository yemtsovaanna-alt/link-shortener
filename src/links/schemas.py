import uuid
from datetime import datetime

from pydantic import BaseModel, HttpUrl


class LinkCreate(BaseModel):
    original_url: HttpUrl
    custom_alias: str | None = None
    expires_at: datetime | None = None


class LinkRead(BaseModel):
    id: uuid.UUID
    short_code: str
    original_url: str
    owner_id: uuid.UUID | None
    created_at: datetime
    expires_at: datetime | None
    access_count: int

    model_config = {"from_attributes": True}


class LinkUpdate(BaseModel):
    original_url: HttpUrl
    expires_at: datetime | None = None


class LinkStats(BaseModel):
    id: uuid.UUID
    short_code: str
    original_url: str
    access_count: int
    created_at: datetime
    last_accessed: datetime | None
    expires_at: datetime | None

    model_config = {"from_attributes": True}
