import os
import json
import requests

from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional

CLICKHOUSE_URL = os.getenv(
    "CLICKHOUSE_URL",
    "http://clickhouse-service.default.svc.cluster.local:8123/"
)

CLICKHOUSE_DB = os.getenv("CLICKHOUSE_DB", "default")
CLICKHOUSE_USER = os.getenv("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "")

app = FastAPI(title="Analytics Service")


class Event(BaseModel):
    property_id: Optional[int] = None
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

    data["timestamp"] = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M:%S")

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

    except requests.RequestException:
        raise HTTPException(
            status_code=503,
            detail="ClickHouse connection failed"
        )