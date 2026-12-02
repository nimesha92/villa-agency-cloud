import os
from fastapi import FastAPI
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=3,
                       max_overflow=2, pool_recycle=1800,
                       connect_args={"connect_timeout": 10})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

class AgentDB(Base):
    __tablename__ = "agents"
    agent_id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String, nullable=False)
    email_address = Column(String, nullable=False)
    contact_number = Column(String, nullable=False)
    area_of_specialization = Column(String, nullable=False)
    assigned_property_count = Column(Integer, default=0)

Base.metadata.create_all(bind=engine)

class AgentCreate(BaseModel):
    agent_name: str
    email_address: str
    contact_number: str
    area_of_specialization: str
    assigned_property_count: int = 0

app = FastAPI(title="Agent Service")

@app.get("/health")
def health():
    return {"status": "healthy", "service": "agent-service"}

@app.post("/agents")
def create_agent(agent: AgentCreate):
    with SessionLocal() as db:
        new_agent = AgentDB(**agent.model_dump())
        db.add(new_agent)
        db.commit()
        db.refresh(new_agent)

        return new_agent

@app.get("/agents")
def list_agents():
    with SessionLocal() as db:
        items = db.query(AgentDB).all()

        return items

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
