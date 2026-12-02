import os
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, DateTime, text
from sqlalchemy.orm import declarative_base, sessionmaker
import requests
import logging
DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=3,
                       max_overflow=2, pool_recycle=1800,
                       connect_args={"connect_timeout": 10})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

SERVERLESS_WEBHOOK_URL = os.getenv("SERVERLESS_WEBHOOK_URL", "")
ENQUIRY_THRESHOLD = int(os.getenv("ENQUIRY_THRESHOLD", "10"))

class EnquiryDB(Base):
    __tablename__ = "enquiries"
    enquiry_id = Column(Integer, primary_key=True, index=True)
    property_id = Column(Integer, nullable=False, index=True)
    customer_name = Column(String, nullable=False)
    customer_email = Column(String, nullable=False)
    contact_number = Column(String, nullable=False)
    preferred_viewing_datetime = Column(String, nullable=False)
    enquiry_message = Column(String, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    enquiry_status = Column(String, default="New")

Base.metadata.create_all(bind=engine)
class EnquiryCreate(BaseModel):
    property_id: int
    customer_name: str
    customer_email: str
    contact_number: str
    preferred_viewing_datetime: str
    enquiry_message: str
    enquiry_status: str = "New"

app = FastAPI(title="Viewing and Enquiry Service")
@app.get("/health")
def health():
    return {"status": "healthy", "service": "enquiry-service"}

@app.post("/enquiries")
def create_enquiry(enquiry: EnquiryCreate):
    with SessionLocal() as db:
        new_enquiry = EnquiryDB(**enquiry.model_dump())
        db.add(new_enquiry)
        db.commit()
        db.refresh(new_enquiry)
        total_count = db.query(EnquiryDB).filter(EnquiryDB.property_id == enquiry.property_id).count()
    triggered = False
    if total_count > ENQUIRY_THRESHOLD:
        payload = {"property_id": enquiry.property_id, "total_enquiries": total_count,
                   "timestamp": datetime.now(timezone.utc).isoformat(),
                   "message": f"Threshold exceeded ({total_count} enquiries) for Property ID {enquiry.property_id}"}
        if SERVERLESS_WEBHOOK_URL:
            try:
                requests.post(SERVERLESS_WEBHOOK_URL, json=payload, timeout=5).raise_for_status()
                triggered = True
            except requests.RequestException:
                logging.getLogger(__name__).warning("Serverless webhook failed")
    return {"enquiry": new_enquiry, "total_enquiries_for_property": total_count, "serverless_triggered": triggered}

@app.get("/enquiries")
def list_enquiries():
    with SessionLocal() as db:
        return db.query(EnquiryDB).all()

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
