import uuid
from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from src.schemas import EventCreate, EventResponse

def test_event_create_defaults():
    """
    Test that default_factory successfully generates event_id and timestamp
    when omitted by the client.
    """
    data = {
        "event_type": "page_view",
        "payload": {"url": "https://example.com"}
    }
    event = EventCreate(**data)
    
    # Assert generated fields are present and valid
    assert isinstance(event.event_id, uuid.UUID)
    assert isinstance(event.timestamp, datetime)
    assert event.event_type == "page_view"
    assert event.payload == {"url": "https://example.com"}
    
    # Assert timestamp is close to current time and timezone-aware
    assert event.timestamp.tzinfo is not None
    assert event.timestamp.tzinfo == timezone.utc
    time_diff = (datetime.now(timezone.utc) - event.timestamp).total_seconds()
    assert abs(time_diff) < 5

def test_event_create_custom_values():
    """
    Test that custom event_id and timestamp provided by the client are preserved.
    """
    custom_id = uuid.uuid4()
    custom_time = datetime(2023, 10, 1, 12, 0, 0, tzinfo=timezone.utc)
    
    data = {
        "event_type": "purchase",
        "payload": {"amount": 99.99},
        "event_id": custom_id,
        "timestamp": custom_time
    }
    event = EventCreate(**data)
    
    assert event.event_id == custom_id
    assert event.timestamp == custom_time

def test_event_create_validation_errors():
    """
    Test schema validation constraints and type enforcement.
    """
    # 1. Missing event_type
    with pytest.raises(ValidationError):
        EventCreate(payload={"data": 1})

    # 2. Empty event_type (violating min_length=1 constraint)
    with pytest.raises(ValidationError):
        EventCreate(event_type="", payload={"data": 1})

    # 3. Missing payload
    with pytest.raises(ValidationError):
        EventCreate(event_type="click")

    # 4. Invalid uuid format
    with pytest.raises(ValidationError):
        EventCreate(event_type="click", payload={}, event_id="invalid-uuid")

    # 5. Invalid timestamp format
    with pytest.raises(ValidationError):
        EventCreate(event_type="click", payload={}, timestamp="not-a-date")

def test_event_response_orm_mapping():
    """
    Test that EventResponse can be correctly instantiated from dictionary-like
    or attribute-like structures, validating model_config.
    """
    class MockORMObject:
        def __init__(self, id, event_id, event_type, timestamp, payload):
            self.id = id
            self.event_id = event_id
            self.event_type = event_type
            self.timestamp = timestamp
            self.payload = payload

    mock_db_event = MockORMObject(
        id=uuid.uuid4(),
        event_id=uuid.uuid4(),
        event_type="api_call",
        timestamp=datetime.now(timezone.utc),
        payload={"status": 200}
    )

    # Convert using model_validate / from_orm
    response = EventResponse.model_validate(mock_db_event)
    
    assert response.id == mock_db_event.id
    assert response.event_id == mock_db_event.event_id
    assert response.event_type == "api_call"
    assert response.payload == {"status": 200}
