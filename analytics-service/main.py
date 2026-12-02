import os
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, DateTime, text
from sqlalchemy.orm import declarative_base, sessionmaker
from fastapi.middleware.cors import CORSMiddleware
DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=3,
                       max_overflow=2, pool_recycle=1800,
                       connect_args={"connect_timeout": 10})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

class EventDB(Base):
    __tablename__ = "events"
    event_id = Column(Integer, primary_key=True)
    event_type = Column(String, nullable=False)
    property_category = Column(String, nullable=False)
    page_url = Column(String, nullable=False)
    session_id = Column(String, nullable=False)
    engagement_value = Column(String, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Villa Web Analytics Collector")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class AnalyticsEvent(BaseModel):
    event_type: str
    property_category: str = "General"
    page_url: str = "/"
    session_id: str = "anon"
    engagement_value: str = ""

@app.get("/health")
def health():
    return {"status": "healthy", "service": "analytics-service"}

@app.post("/track")
def track_event(event: AnalyticsEvent):
    with SessionLocal() as db:
        row = EventDB(**event.model_dump())
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"status": "recorded", "event_id": row.event_id}

@app.get("/ready")
def ready():
    from sqlalchemy import text
    from sqlalchemy.exc import SQLAlchemyError
    from fastapi import HTTPException
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ready"}
