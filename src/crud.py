from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
from . import models, schemas

def create_event(db: Session, event: schemas.EventCreate) -> models.Event:
    """
    Persist an event to the database.
    Raises IntegrityError if the event_id is already present (unique constraint violation).
    """
    db_event = models.Event(
        event_id=event.event_id,
        event_type=event.event_type,
        timestamp=event.timestamp,
        payload=event.payload
    )
    db.add(db_event)
    try:
        db.commit()
        db.refresh(db_event)
        return db_event
    except IntegrityError as e:
        db.rollback()
        raise e

def get_events(
    db: Session, 
    skip: int = 0, 
    limit: int = 10, 
    event_type: Optional[str] = None
) -> List[models.Event]:
    """
    Retrieve stored events applying offset (skip), limit, and optional type filtering.
    """
    query = db.query(models.Event)
    if event_type:
        query = query.filter(models.Event.event_type == event_type)
    return query.offset(skip).limit(limit).all()
