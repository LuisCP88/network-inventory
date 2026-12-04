"""Read endpoints for the device inventory."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Device
from ..schemas import DeviceOut

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
def list_devices(status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Device)
    if status:
        query = query.filter(Device.status == status)
    return query.order_by(Device.ip).all()


@router.get("/{device_id}", response_model=DeviceOut)
def get_device(device_id: int, db: Session = Depends(get_db)):
    device = db.query(Device).filter(Device.id == device_id).one_or_none()
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device
