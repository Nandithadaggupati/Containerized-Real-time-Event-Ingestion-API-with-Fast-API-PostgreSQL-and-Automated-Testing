from sqlalchemy import Column, String, DateTime
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
from .database import Base
from sqlalchemy.ext.compiler import compiles

# Add custom compilation rules to support SQLite testing with Postgres-specific types
@compiles(UUID, "sqlite")
def compile_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"

@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "TEXT"

class Event(Base):
    __tablename__ = "events"
    
    # Internal database primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # External unique identifier supplied by client or generated
    event_id = Column(UUID(as_uuid=True), unique=True, index=True, nullable=False)
    
    # Event metadata
    event_type = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime(timezone=True), index=True, nullable=False)
    
    # Unstructured data stored in PostgreSQL binary JSON format
    payload = Column(JSONB, nullable=False)
