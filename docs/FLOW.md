# python-snowflake flow

## High-level flow

```mermaid
flowchart LR
    A([Start]) --> B[Snowflake on AWS]
    B --> C[Extract data]
    C --> D[Pydantic → JSON]
    D --> E[DB2]
    E --> F[Insert as CLOB]
    F --> G[Verify read-back]
    G --> H([End])
```

| Step | What happens |
|------|----------------|
| **Snowflake on AWS** | Connect using `.env` credentials; create test schema if needed. |
| **Extract data** | Query `TEST_DB.TEST_SCHEMA.SAMPLE_DATA`, return rows as Pydantic models. |
| **Pydantic → JSON** | Serialize models to a single JSON string (e.g. for logging). |
| **DB2** | Connect to DB2; ensure `SAMPLE_DATA_JSON` table exists. |
| **Insert as CLOB** | Insert the full JSON string into one CLOB column row. |
| **Verify read-back** | Read the latest row back and confirm length/content. |

---

## Detailed flow (Snowflake path)

```mermaid
flowchart TB
    subgraph start[" "]
        A([Run main.py])
    end

    subgraph config["Configuration"]
        B[Load .env]
        C[get_connection_params]
        D[Read SNOWFLAKE_ACCOUNT, USER, PASSWORD]
    end

    subgraph connect["Connection"]
        E[Connect to Snowflake on AWS]
        F{Connected?}
        G[404 → Check account/region]
    end

    subgraph schema["Test schema"]
        H[CREATE DATABASE TEST_DB]
        I[CREATE SCHEMA TEST_SCHEMA]
        J[CREATE TABLE SAMPLE_DATA]
        K[INSERT sample rows]
    end

    subgraph extract["Extract"]
        L[Execute SELECT query]
        M[Fetch rows]
        N[Build list of dicts]
        O[json.dumps]
    end

    subgraph output["Output"]
        P[Print JSON]
        Q([End])
    end

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F -->|Yes| H
    F -->|404| G
    H --> I
    I --> J
    J --> K
    K --> L
    L --> M
    M --> N
    N --> O
    O --> P
    P --> Q
```

## Simplified flow (with DB2 CLOB)

```mermaid
flowchart LR
    A[.env] --> B[Snowflake]
    B --> C[Create schema / Query]
    C --> D[Pydantic models]
    D --> E[JSON string]
    E --> F[DB2]
    F --> G[Insert JSON as CLOB]
```

## Components

| Step | Module | Description |
|------|--------|-------------|
| Load .env | `snowflake_client`, `db2_client` | `python-dotenv` loads `.env` on import (optional). |
| Snowflake params | `get_connection_params()` | Reads SNOWFLAKE_ACCOUNT, USER, PASSWORD (and optional role, warehouse, database, schema). |
| Snowflake connect | `get_connection()` | Uses `snowflake.connector.connect()`; on 404, raises a clear `ValueError`. |
| Schema | `create_test_schema()` | Creates `TEST_DB.TEST_SCHEMA.SAMPLE_DATA` and inserts sample rows. |
| Extract | `fetch_as_models()` | Runs query, returns `list[SampleDataRow]`. JSON string built from `model_dump(mode="json")`. |
| DB2 connect | `db2_client.get_connection()` | Connects via `ibm_db_dbi` (TCP/IP). |
| DB2 JSON table | `ensure_json_table()` | Creates `SAMPLE_DATA_JSON` (json_data CLOB, inserted_at) if not exists. |
| DB2 CLOB insert | `insert_json_clob()` | Inserts the full JSON string into one CLOB row. |
| Entry | `main.py` | Snowflake → fetch_as_models → JSON string → DB2 ensure_json_table → insert_json_clob. |
