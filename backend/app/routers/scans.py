"""Ingest endpoint for scanner reports (API key protected)."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Device
from ..schemas import ScanReport
from ..security import verify_api_key

router = APIRouter(
    prefix="/scan",
    tags=["scan"],
    dependencies=[Depends(verify_api_key)],
)


@router.post("", status_code=202)
def ingest_scan(report: ScanReport, db: Session = Depends(get_db)):
    """Upsert devices from a scan report.

    Devices not present in this report keep their previous data;
    a later iteration can mark them as 'down' after N missed scans.
    """
    now = datetime.now(timezone.utc)
    for host in report.hosts:
        device = db.query(Device).filter(Device.ip == host.ip).one_or_none()
        if device is None:
            device = Device(ip=host.ip)
            db.add(device)
        device.mac = host.mac
        device.hostname = host.hostname
        device.status = host.status
        device.open_ports = [p.model_dump() for p in host.open_ports]
        device.last_seen = now
    db.commit()
    return {"received": len(report.hosts)}
