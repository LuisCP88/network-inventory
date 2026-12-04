"""Configuration via environment variables (12-factor style)."""

import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://inventory:inventory@db:5432/inventory",
)

# Shared secret between the scanner agent and the API.
# ALWAYS override in real deployments (.env / secrets manager).
API_KEY = os.getenv("API_KEY", "change-me")
