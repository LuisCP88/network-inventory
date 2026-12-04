"""Network Inventory API — entry point."""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from .database import Base, engine
from .routers import devices, scans

# --- Prometheus metrics (SRE-style: latency + errors per endpoint) ---
REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds", "Request latency", ["method", "path"]
)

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
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(devices.router)
app.include_router(scans.router)
