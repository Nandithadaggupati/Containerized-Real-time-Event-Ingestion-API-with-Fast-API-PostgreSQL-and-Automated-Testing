import uuid
from datetime import datetime, timezone
import pytest
from fastapi import status

from src import models

def test_health_check(client):
    """
    Test GET /health succeeds when database connection is healthy.
    """
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "healthy", "database": "connected"}

def test_health_check_failure(client, db):
    """
    Test GET /health returns 500 when database connectivity is broken.
    """
    # Force a failure by dropping all tables or closing/altering the DB engine connection.
    # A simple way to test is to drop the tables. Wait, dropping tables might not fail SELECT 1.
    # To fail SELECT 1, we can execute a drop database or shut the session down.
    # In SQLite, closing the connection or dropping engine bind will fail.
    db.bind.dispose()  # Close the underlying connection pool
    
    # Alternatively, we can override or mock the query to raise an exception.
    # For SQLite, the easiest way is calling db.close() or disposing the engine.
    # Let's mock or just close/bind dispose. Let's make a call.
    # Actually, we can run raw close or override the engine with a fake URL.
    # But a clean mock of db.execute is also fine. Let's just do a mock or keep it simple.
    # Let's verify by checking health check with bad execution:
    # We can patch db.execute to throw an OperationalError or database Exception.
    from unittest.mock import patch
    with patch("sqlalchemy.orm.Session.execute", side_effect=Exception("Connection refused")):
        response = client.get("/health")
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "Database connection failed" in response.json()["detail"]

def test_create_event_success_complete(client):
    """
    Test POST /events with a fully populated payload.
    """
    event_id = str(uuid.uuid4())
    timestamp = "2026-07-30T12:00:00Z"
    payload = {
        "event_type": "button_click",
        "event_id": event_id,
        "timestamp": timestamp,
        "payload": {"button_id": "submit-btn", "user_agent": "Mozilla/5.0"}
    }
    
    response = client.post("/events", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    
    data = response.json()
    assert "id" in data
    assert data["event_type"] == "button_click"
    assert data["event_id"] == event_id
    # Assert timestamp matches or is equivalent parsed datetime
    assert data["payload"] == {"button_id": "submit-btn", "user_agent": "Mozilla/5.0"}

def test_create_event_success_defaults(client):
    """
    Test POST /events with omitted event_id and timestamp.
    Defaults must be generated.
    """
    payload = {
        "event_type": "app_open",
        "payload": {"platform": "iOS"}
    }
    
    response = client.post("/events", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    
    data = response.json()
    assert "id" in data
    assert "event_id" in data
    assert "timestamp" in data
    assert data["event_type"] == "app_open"
    assert data["payload"] == {"platform": "iOS"}

def test_create_event_invalid_schema(client):
    """
    Test POST /events returns 422 when required schema fields are missing or invalid.
    """
    # 1. Missing event_type
    response = client.post("/events", json={"payload": {}})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # 2. Empty event_type string
    response = client.post("/events", json={"event_type": "", "payload": {}})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # 3. Missing payload
    response = client.post("/events", json={"event_type": "hover"})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # 4. Invalid data types
    response = client.post("/events", json={"event_type": "hover", "payload": "not-a-dict"})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

def test_create_event_duplicate_id(client):
    """
    Test POST /events returns 400 Bad Request when attempting to insert duplicate event_id.
    """
    event_id = str(uuid.uuid4())
    payload = {
        "event_type": "signup",
        "event_id": event_id,
        "payload": {"username": "john_doe"}
    }
    
    # First insert: succeeds
    response1 = client.post("/events", json=payload)
    assert response1.status_code == status.HTTP_201_CREATED

    # Second insert: fails due to unique event_id constraint
    response2 = client.post("/events", json=payload)
    assert response2.status_code == status.HTTP_400_BAD_REQUEST
    assert "already exists" in response2.json()["detail"]

def test_get_events_pagination_and_filtering(client, db):
    """
    Test GET /events pagination (skip, limit) and event_type filtering.
    """
    # Seed mock events directly to the test database
    events_data = [
        models.Event(
            id=uuid.uuid4(),
            event_id=uuid.uuid4(),
            event_type="click" if i % 2 == 0 else "scroll",
            timestamp=datetime.now(timezone.utc),
            payload={"index": i}
        )
        for i in range(15)
    ]
    db.add_all(events_data)
    db.commit()

    # 1. Test pagination (default: skip=0, limit=10)
    response = client.get("/events")
    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 10

    # 2. Test pagination limit
    response = client.get("/events?limit=5")
    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 5

    # 3. Test pagination offset (skip)
    response = client.get("/events?skip=12&limit=5")
    assert response.status_code == status.HTTP_200_OK
    # Out of 15 seeded events, skipping 12 leaves exactly 3 events
    assert len(response.json()) == 3

    # 4. Test filtering by event_type
    response = client.get("/events?event_type=click&limit=20")
    assert response.status_code == status.HTTP_200_OK
    events = response.json()
    # 8 clicks (indices: 0, 2, 4, 6, 8, 10, 12, 14)
    assert len(events) == 8
    assert all(e["event_type"] == "click" for e in events)

    # 5. Test filtering with no matches
    response = client.get("/events?event_type=nonexistent")
    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 0
