"""Network Inventory API — entry point."""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from .database import Base, SessionLocal, engine
from .models import Device
from .routers import devices, scans

# --- Prometheus metrics (SRE-style: latency + errors per endpoint) ---
REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds", "Request latency", ["method", "path"]
)
# --- Device inventory metrics (for alerting on down devices) ---
DEVICES_TOTAL = Gauge("network_devices_total", "Total known devices")
DEVICES_UP = Gauge("network_devices_up", "Devices currently up")
DEVICES_DOWN = Gauge("network_devices_down", "Devices currently down")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Simple auto-migration for the skeleton; switch to Alembic later.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Network Inventory API", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed = time.time() - start
    REQUEST_COUNT.labels(request.method, request.url.path, response.status_code).inc()
    REQUEST_LATENCY.labels(request.method, request.url.path).observe(elapsed)
    return response


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}


@app.get("/metrics", tags=["meta"])
def metrics():
    # Refresh device gauges from the DB on each scrape.
    # If the DB is unreachable (e.g. unit tests), keep serving HTTP metrics.
    try:
        db = SessionLocal()
        try:
            total = db.query(Device).count()
            up = db.query(Device).filter(Device.status == "up").count()
            DEVICES_TOTAL.set(total)
            DEVICES_UP.set(up)
            DEVICES_DOWN.set(total - up)
        finally:
            db.close()
    except Exception:
        pass
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(devices.router)
app.include_router(scans.router)
