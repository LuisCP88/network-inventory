"""Database models."""

from sqlalchemy import JSON, Column, DateTime, Integer, String, func

from .database import Base


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    ip = Column(String(45), unique=True, index=True, nullable=False)
    mac = Column(String(17), nullable=True)
    hostname = Column(String(255), nullable=True)
    open_ports = Column(JSON, default=list)
    status = Column(String(10), default="up")
    subnet = Column(String(18), nullable=True, index=True)
    last_seen = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
