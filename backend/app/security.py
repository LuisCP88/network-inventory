"""API key authentication for the scanner ingest endpoint."""

from fastapi import Header, HTTPException, status

from .config import API_KEY


async def verify_api_key(x_api_key: str = Header(...)) -> None:
    if x_api_key != API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
