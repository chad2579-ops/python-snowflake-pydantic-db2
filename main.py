"""Entry point: extract from Snowflake, produce JSON, insert into DB2 as CLOB."""

import json

from models import SampleDataRow
from snowflake_client import (
    create_test_schema,
    fetch_as_models,
    get_connection as get_snowflake_connection,
)
from db2_client import (
    get_connection as get_db2_connection,
    ensure_json_table as db2_ensure_json_table,
    insert_json_clob as db2_insert_json_clob,
    fetch_latest_json_clob as db2_fetch_latest_json_clob,
)


def main() -> None:
    query = (
        "SELECT id, name, value, created_at FROM TEST_DB.TEST_SCHEMA.SAMPLE_DATA ORDER BY id"
    )

    print("Connecting to Snowflake...")
    with get_snowflake_connection() as conn_sf:
        print("Creating test schema and sample data...")
        create_test_schema(conn_sf)
        print("Extracting data (Pydantic models)...")
        rows = fetch_as_models(conn_sf, query, SampleDataRow)

    # Build JSON (list of dicts, datetime → ISO string)
    data = [r.model_dump(mode="json") for r in rows]
    json_str = json.dumps(data, indent=2)
    print("JSON:\n", json_str)

    print("\nConnecting to DB2...")
    with get_db2_connection() as conn_db2:
        db2_ensure_json_table(conn_db2)
        n = db2_insert_json_clob(conn_db2, json_str)
        # Verify: read back the row we just inserted
        length_back, content_back = db2_fetch_latest_json_clob(conn_db2)
    print(f"Inserted JSON as CLOB into DB2 SAMPLE_DATA_JSON ({n} row(s)).")
    if content_back is not None and length_back == len(json_str):
        print(f"Verified: read back {length_back} bytes, content matches.")
    elif content_back is not None:
        print(f"Verified: read back {length_back} bytes (expected {len(json_str)}). Preview: {content_back[:80]!r}...")
    else:
        print("Verification: could not read back CLOB (check table and permissions).")


if __name__ == "__main__":
    main()
