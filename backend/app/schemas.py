"""Pydantic schemas (API contracts)."""

from datetime import datetime

from pydantic import BaseModel


class PortInfo(BaseModel):
    port: int
    protocol: str = "tcp"
    service: str | None = None


class HostResult(BaseModel):
    ip: str
    mac: str | None = None
    hostname: str | None = None
    status: str = "up"
    open_ports: list[PortInfo] = []


class ScanReport(BaseModel):
    """Payload sent by the scanner agent after each nmap run."""

    subnet: str
    scanned_at: datetime
    hosts: list[HostResult]


class DeviceOut(BaseModel):
    id: int
    ip: str
    mac: str | None
    hostname: str | None
    status: str
    open_ports: list
    last_seen: datetime

    model_config = {"from_attributes": True}
