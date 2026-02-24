"""Snowflake client: connect, create test schema, and extract data to JSON."""

from __future__ import annotations

import json
import os
from pathlib import Path
from contextlib import contextmanager
from typing import Any, TypeVar

try:
    import dotenv
    dotenv.load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass  # .env not loaded; use exported env vars or install python-dotenv

import snowflake.connector
from snowflake.connector import errors as snowflake_errors
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


def get_connection_params() -> dict[str, Any]:
    """
    Build connection params from environment variables.
    For Snowflake on AWS, use an account identifier like:
      - <account_locator>.<region>       e.g. abc12345.us-east-1
      - <account_locator>.<region>.aws  e.g. abc12345.us-east-1.aws
    (Find yours in the Snowflake URL: https://<account>.snowflakecomputing.com)
    """
    account = (os.environ.get("SNOWFLAKE_ACCOUNT") or "").strip()
    # Snowflake host expects lowercase region with hyphen (e.g. us-east-2), not US_EAST_2
    if account and "." in account:
        parts = account.split(".")
        if len(parts) >= 2 and "_" in parts[-1]:
            parts[-1] = parts[-1].lower().replace("_", "-")
            account = ".".join(parts)
    user = os.environ.get("SNOWFLAKE_USER")
    password = os.environ.get("SNOWFLAKE_PASSWORD")
    role = os.environ.get("SNOWFLAKE_ROLE", "")
    warehouse = os.environ.get("SNOWFLAKE_WAREHOUSE", "")
    database = os.environ.get("SNOWFLAKE_DATABASE", "")
    schema = os.environ.get("SNOWFLAKE_SCHEMA", "")

    if not account or not user or not password:
        raise ValueError(
            "Snowflake credentials not set. Either:\n"
            "  1. Copy .env.example to .env and set SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD\n"
            "  2. Export those variables in your shell before running\n"
            "Install python-dotenv (uv sync) so that .env is loaded automatically."
        )

    params: dict[str, Any] = {
        "account": account,
        "user": user,
        "password": password,
    }
    if role:
        params["role"] = role
    if warehouse:
        params["warehouse"] = warehouse
    if database:
        params["database"] = database
    if schema:
        params["schema"] = schema
    return params


@contextmanager
def get_connection():
    """Context manager for a Snowflake connection."""
    params = get_connection_params()
    try:
        conn = snowflake.connector.connect(**params)
    except snowflake_errors.HttpError as e:
        if "404" in str(e) or getattr(e, "errno", None) == 290404:
            raise ValueError(
                "Snowflake returned 404 (account/region not found). "
                "Check SNOWFLAKE_ACCOUNT: use the exact account locator and region from your Snowflake URL. "
                "In Snowsight: open your worksheet URL or go to Admin → Billing & accounts to see the account identifier. "
                "Examples: your_locator.us-east-1 or your_locator.us-east-2.aws"
            ) from e
        raise
    try:
        yield conn
    finally:
        conn.close()


def create_test_schema(conn: snowflake.connector.SnowflakeConnection) -> None:
    """
    Create a test schema and a sample table with data.
    Safe to run multiple times (uses CREATE IF NOT EXISTS / REPLACE).
    """
    cursor = conn.cursor()
    try:
        cursor.execute("CREATE DATABASE IF NOT EXISTS TEST_DB")
        cursor.execute("CREATE SCHEMA IF NOT EXISTS TEST_DB.TEST_SCHEMA")
        cursor.execute(
            """
            CREATE OR REPLACE TABLE TEST_DB.TEST_SCHEMA.SAMPLE_DATA (
                id INTEGER,
                name VARCHAR(100),
                value NUMBER(10,2),
                created_at TIMESTAMP_NTZ
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO TEST_DB.TEST_SCHEMA.SAMPLE_DATA (id, name, value, created_at)
            VALUES
                (1, 'Alpha', 100.50, CURRENT_TIMESTAMP()),
                (2, 'Beta', 200.75, CURRENT_TIMESTAMP()),
                (3, 'Gamma', 300.00, CURRENT_TIMESTAMP())
            """
        )
        conn.commit()
    finally:
        cursor.close()


def fetch_as_models(
    conn: snowflake.connector.SnowflakeConnection,
    query: str,
    model: type[T],
) -> list[T]:
    """
    Execute a query and return rows as Pydantic model instances.
    Column names must match the model's field names.
    """
    cursor = conn.cursor()
    try:
        cursor.execute(query)
        columns = [d[0].lower() for d in cursor.description]
        rows = cursor.fetchall()
        return [model.model_validate(dict(zip(columns, row))) for row in rows]
    finally:
        cursor.close()


def extract_to_json(
    conn: snowflake.connector.SnowflakeConnection,
    query: str,
    *,
    model: type[BaseModel] | None = None,
) -> str:
    """
    Execute a query and return the result set as a JSON string.
    If `model` is provided, rows are validated as that Pydantic model and
    serialized to JSON; otherwise returns a list of row dicts as JSON.
    """
    if model is not None:
        items = fetch_as_models(conn, query, model)
        return json.dumps(
            [m.model_dump(mode="json") for m in items],
            indent=2,
        )
    cursor = conn.cursor()
    try:
        cursor.execute(query)
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return json.dumps(data, default=str, indent=2)
    finally:
        cursor.close()


def main() -> None:
    """Create test schema, extract data, and print JSON."""
    with get_connection() as conn:
        create_test_schema(conn)
        json_str = extract_to_json(
            conn,
            "SELECT id, name, value, created_at FROM TEST_DB.TEST_SCHEMA.SAMPLE_DATA ORDER BY id",
        )
    print(json_str)


if __name__ == "__main__":
    main()
