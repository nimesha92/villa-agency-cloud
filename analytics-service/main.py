import os
import json
import logging
import requests

from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("analytics-service")

CLICKHOUSE_URL = os.getenv(
    "CLICKHOUSE_URL",
    "http://clickhouse-service.default.svc.cluster.local:8123/"
)

CLICKHOUSE_DB = os.getenv("CLICKHOUSE_DB", "default")
CLICKHOUSE_USER = os.getenv("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "")

app = FastAPI(title="Analytics Service")
#test


class Event(BaseModel):
    model_config = ConfigDict(extra="ignore")

    property_id: int = 0
    property_category: str
    event_type: str


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "analytics-service"
    }


@app.post("/track")
def track(event: Event):
    data = event.model_dump()
    data["timestamp"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    try:
        response = requests.post(
            CLICKHOUSE_URL,
            params={
                "database": CLICKHOUSE_DB,
                "query": "INSERT INTO events FORMAT JSONEachRow"
            },
            auth=(CLICKHOUSE_USER, CLICKHOUSE_PASSWORD),
            data=json.dumps(data) + "\n",
            timeout=10
        )
        response.raise_for_status()

        return {
            "status": "success",
            "event": data
        }

    except requests.RequestException as exc:
        body_detail = exc.response.text.strip() if getattr(exc, "response", None) is not None else ""
        detail = f"ClickHouse connection failed: {body_detail or str(exc)}"
        logger.error(detail)
        raise HTTPException(
            status_code=503,
            detail=detail
        )