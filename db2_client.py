"""DB2 client: connect and insert Snowflake-extracted data."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any

try:
    import dotenv
    dotenv.load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

import ibm_db_dbi


def get_connection_params() -> dict[str, str]:
    """Build DB2 connection params from environment variables."""
    host = os.environ.get("DB2_HOST")
    port = os.environ.get("DB2_PORT", "50000")
    database = os.environ.get("DB2_DATABASE")
    user = os.environ.get("DB2_USER")
    password = os.environ.get("DB2_PASSWORD")
    schema = os.environ.get("DB2_SCHEMA", "").strip()

    if not all((host, database, user, password)):
        raise ValueError(
            "DB2 credentials not set. Set DB2_HOST, DB2_DATABASE, DB2_USER, DB2_PASSWORD in .env"
        )

    # Uncataloged connection string (TCP/IP)
    conn_str = (
        f"DATABASE={database};"
        f"HOSTNAME={host};"
        f"PORT={port};"
        f"PROTOCOL=TCPIP;"
        f"UID={user};"
        f"PWD={password};"
    )
    return {"conn_str": conn_str, "schema": schema}


@contextmanager
def get_connection():
    """Context manager for a DB2 connection (DB-API 2.0)."""
    params = get_connection_params()
    conn = ibm_db_dbi.connect(params["conn_str"], "", "")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# Table and column names
DB2_TABLE = "SAMPLE_DATA"
DB2_JSON_TABLE = "SAMPLE_DATA_JSON"  # Table that stores JSON as CLOB
DB2_SCHEMA_ENV_KEY = "DB2_SCHEMA"


def _qualified_table() -> str:
    schema = (os.environ.get(DB2_SCHEMA_ENV_KEY) or "").strip()
    if schema:
        return f'"{schema}"."{DB2_TABLE}"'
    return f'"{DB2_TABLE}"'


def _qualified_json_table() -> str:
    schema = (os.environ.get(DB2_SCHEMA_ENV_KEY) or "").strip()
    if schema:
        return f'"{schema}"."{DB2_JSON_TABLE}"'
    return f'"{DB2_JSON_TABLE}"'


def ensure_table(conn: Any) -> None:
    """
    Create the SAMPLE_DATA table in DB2 if it does not exist.
    Matches Snowflake TEST_DB.TEST_SCHEMA.SAMPLE_DATA structure.
    """
    table = _qualified_table()
    sql = f"""
    CREATE TABLE {table} (
        id INTEGER NOT NULL,
        name VARCHAR(100),
        value DECIMAL(10,2),
        created_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """
    cur = conn.cursor()
    try:
        cur.execute(sql)
    except Exception as e:
        msg = str(e).lower()
        # DB2 object already exists (e.g. SQL0668N, 42710, or message text)
        if "already exists" in msg or "42710" in str(e) or "duplicate" in msg:
            pass
        else:
            raise
    finally:
        cur.close()


def insert_rows(conn: Any, rows: list[dict[str, Any]]) -> int:
    """
    Insert rows (list of dicts with id, name, value, created_at) into DB2 SAMPLE_DATA.
    Call delete_all_sample_data(conn) first if you want to replace existing data.
    """
    if not rows:
        return 0
    table = _qualified_table()
    cur = conn.cursor()
    try:
        cur.executemany(
            f'INSERT INTO {table} (id, name, value, created_at) VALUES (?, ?, ?, ?)',
            [
                (r["id"], r["name"], r["value"], r["created_at"])
                for r in rows
            ],
        )
        return len(rows)
    finally:
        cur.close()


def delete_all_sample_data(conn: Any) -> int:
    """Delete all rows from SAMPLE_DATA (useful before re-inserting)."""
    table = _qualified_table()
    cur = conn.cursor()
    try:
        cur.execute(f"DELETE FROM {table}")
        return cur.rowcount
    finally:
        cur.close()


# --- JSON as CLOB ---

def ensure_json_table(conn: Any) -> None:
    """
    Create the SAMPLE_DATA_JSON table if it does not exist.
    One row per insert: json_data (CLOB), inserted_at (timestamp).
    """
    table = _qualified_json_table()
    sql = f"""
    CREATE TABLE {table} (
        json_data CLOB(2M),
        inserted_at TIMESTAMP NOT NULL DEFAULT CURRENT TIMESTAMP
    )
    """
    cur = conn.cursor()
    try:
        cur.execute(sql)
    except Exception as e:
        msg = str(e).lower()
        if "already exists" in msg or "42710" in str(e) or "duplicate" in msg:
            pass
        else:
            raise
    finally:
        cur.close()


def insert_json_clob(conn: Any, json_str: str) -> int:
    """
    Insert the given JSON string into SAMPLE_DATA_JSON as a CLOB.
    Returns the number of rows inserted (1).
    """
    table = _qualified_json_table()
    cur = conn.cursor()
    try:
        cur.execute(
            f"INSERT INTO {table} (json_data) VALUES (?)",
            (json_str,),
        )
        return cur.rowcount if cur.rowcount is not None else 1
    finally:
        cur.close()


def fetch_latest_json_clob(conn: Any) -> tuple[int, str | None]:
    """
    Read the most recently inserted JSON CLOB from SAMPLE_DATA_JSON.
    Returns (length_in_bytes, content). Content is None if no rows or on read error.
    """
    table = _qualified_json_table()
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT json_data FROM {table} "
            f"ORDER BY inserted_at DESC FETCH FIRST 1 ROW ONLY"
        )
        row = cur.fetchone()
        if not row or row[0] is None:
            return (0, None)
        clob_value = row[0]
        # CLOB may come back as a string or a readable object
        text = clob_value.read() if hasattr(clob_value, "read") else str(clob_value)
        return (len(text), text)
    except Exception:
        return (0, None)
    finally:
        cur.close()
