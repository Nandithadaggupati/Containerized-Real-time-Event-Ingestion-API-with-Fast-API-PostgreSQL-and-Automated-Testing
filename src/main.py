import os
import time
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from typing import List, Optional

from . import models, schemas, crud, database

app = FastAPI(
    title="Event Ingestion API",
    description="A robust and scalable real-time event ingestion API",
    version="1.0.0"
)

# Create tables on startup with a retry mechanism for PostgreSQL startup delays (skipped in testing)
if not os.getenv("TESTING"):
    @app.on_event("startup")
    def startup_event():
        retries = 10
        while retries > 0:
            try:
                models.Base.metadata.create_all(bind=database.engine)
                break
            except OperationalError as e:
                retries -= 1
                if retries == 0:
                    print("Failed to connect to database after several attempts. Exiting.")
                    raise e
                print(f"Database not ready. Retrying in 2 seconds... ({retries} retries left)")
                time.sleep(2)

def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """
    Verifies actual database connectivity by executing a simple query.
    Returns HTTP 200 on success, and HTTP 500 on database connection failure.
    """
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database connection failed: {str(e)}"
        )

@app.post(
    "/events", 
    response_model=schemas.EventResponse, 
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a new event",
    response_description="The ingested event successfully saved to the database"
)
def create_event(event: schemas.EventCreate, db: Session = Depends(get_db)):
    """
    Ingests a new event, validates its schema, and persists it.
    If event_id or timestamp are not provided, they will be automatically generated.
    """
    try:
        return crud.create_event(db=db, event=event)
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Event with event_id {event.event_id} already exists."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to persist event: {str(e)}"
        )

@app.get(
    "/events", 
    response_model=List[schemas.EventResponse], 
    status_code=status.HTTP_200_OK,
    summary="Retrieve stored events",
    response_description="A list of stored events matching the query filters"
)
def read_events(
    skip: int = 0, 
    limit: int = 10, 
    event_type: Optional[str] = None, 
    db: Session = Depends(get_db)
):
    """
    Retrieve stored events from the database with pagination and optional filtering by event type.
    """
    try:
        events = crud.get_events(db=db, skip=skip, limit=limit, event_type=event_type)
        return events
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to query events: {str(e)}"
        )
