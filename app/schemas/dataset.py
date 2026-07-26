from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DatasetMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    title: str
    description: str
    source: str
    record_count: int
    airports: list[str]
    first_observed_at: datetime | None
    last_observed_at: datetime | None
