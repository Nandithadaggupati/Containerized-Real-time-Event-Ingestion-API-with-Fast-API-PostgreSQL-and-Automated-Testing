import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, ConfigDict

def generate_uuid() -> uuid.UUID:
    return uuid.uuid4()

def generate_timestamp() -> datetime:
    return datetime.now(timezone.utc)

class EventCreate(BaseModel):
    event_type: str = Field(..., min_length=1, description="Type of the event")
    payload: Dict[str, Any] = Field(..., description="Arbitrary JSON payload of the event")
    event_id: uuid.UUID = Field(default_factory=generate_uuid, description="Unique event identifier (UUID4)")
    timestamp: datetime = Field(default_factory=generate_timestamp, description="Timestamp of event occurrence (timezone aware)")

class EventResponse(EventCreate):
    id: uuid.UUID = Field(..., description="Internal database unique identifier")

    # Pydantic v2 configuration to allow serializing from SQLAlchemy models
    model_config = ConfigDict(from_attributes=True)
