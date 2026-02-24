"""Pydantic models for Snowflake query results."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SampleDataRow(BaseModel):
    """One row from TEST_DB.TEST_SCHEMA.SAMPLE_DATA."""

    model_config = ConfigDict(ser_json_timedelta="iso8601")

    id: int
    name: str
    value: float
    created_at: datetime
