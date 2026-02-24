# python-snowflake

This application reads data from **Snowflake on AWS**, serializes it to **JSON** with Pydantic, and inserts that JSON into **DB2 as a CLOB**. Connection settings for both systems come from a `.env` file.

**High-level flow:**

```mermaid
flowchart LR
    A([Start]) --> B[Snowflake on AWS]
    B --> C[Extract data]
    C --> D[Pydantic → JSON]
    D --> E[DB2]
    E --> F[Insert as CLOB]
    F --> G[Verify]
    G --> H([End])
```

More detail: **[docs/FLOW.md](docs/FLOW.md)**.

## Setup

1. **Create a virtual environment and install dependencies**

   Using [uv](https://docs.astral.sh/uv/):

   ```bash
   uv sync
   ```

   Then activate the environment and run the app:

   ```bash
   source .venv/bin/activate   # macOS/Linux
   python main.py
   ```

   Or run without activating: `uv run python main.py`

   Without uv: `pip install -e .`

2. **Configure credentials (Snowflake on AWS)**

   Copy `.env.example` to `.env` and set your Snowflake-on-AWS credentials:

   - **`SNOWFLAKE_ACCOUNT`** – Your AWS account identifier. From the Snowflake URL  
     `https://<account>.snowflakecomputing.com` use the `<account>` part, e.g.  
     `your_locator.us-east-1` or `your_locator.us-east-1.aws`.
   - **`SNOWFLAKE_USER`** – Your Snowflake username.
   - **`SNOWFLAKE_PASSWORD`** – Your Snowflake password.

   Optionally set `SNOWFLAKE_ROLE`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA`.

3. **Configure DB2** (for inserting Snowflake data)

   In `.env`, set:

   - **`DB2_HOST`** – DB2 server hostname.
   - **`DB2_PORT`** – Port (default `50000`).
   - **`DB2_DATABASE`** – Database name.
   - **`DB2_USER`** – DB2 user.
   - **`DB2_PASSWORD`** – DB2 password.
   - **`DB2_SCHEMA`** – Optional schema for DB2 tables (`SAMPLE_DATA_JSON`).

   The app uses an uncataloged TCP/IP connection to DB2. You may need the [IBM DB2 driver](https://pypi.org/project/ibm_db/) and, for some platforms, DB2 client libraries.

   The app loads `.env` automatically when you run `main.py` or use `snowflake_client` / `db2_client`.

## Run

- **Extract from Snowflake and insert JSON into DB2 as CLOB**

  ```bash
  python main.py
  ```

  This will:

  1. Connect to Snowflake, create `TEST_DB.TEST_SCHEMA.SAMPLE_DATA` with sample rows if needed.
  2. Query that table into Pydantic models and print the result as JSON.
  3. Connect to DB2, create `SAMPLE_DATA_JSON` table if needed (columns: `json_data` CLOB, `inserted_at`), and insert the full JSON string as one CLOB row.

- **Use the clients in code**

  ```python
  import json
  from models import SampleDataRow
  from snowflake_client import get_connection, create_test_schema, fetch_as_models
  from db2_client import get_connection as get_db2_connection, ensure_json_table, insert_json_clob

  with get_connection() as conn_sf:
      create_test_schema(conn_sf)
      rows = fetch_as_models(conn_sf, "SELECT * FROM TEST_DB.TEST_SCHEMA.SAMPLE_DATA", SampleDataRow)
  json_str = json.dumps([r.model_dump(mode="json") for r in rows], indent=2)
  with get_db2_connection() as conn_db2:
      ensure_json_table(conn_db2)
      insert_json_clob(conn_db2, json_str)
  ```

## Test schema

The test schema is:

- **Database:** `TEST_DB`
- **Schema:** `TEST_SCHEMA`
- **Table:** `SAMPLE_DATA` (`id`, `name`, `value`, `created_at`)

The same definitions are in `sql/test_schema.sql` if you want to run them manually in Snowflake.

**DB2:** The app inserts the JSON into table `SAMPLE_DATA_JSON` with columns `json_data` (CLOB, up to 2M) and `inserted_at` (timestamp). Each run adds one new row.

### Verifying data in DB2

- **Automatic:** After each run, the script reads back the latest row and prints either `Verified: read back N bytes, content matches.` or a length/preview if something differs.

- **Manual (any DB2 client):** Run:
  ```sql
  SELECT inserted_at, LENGTH(json_data) AS bytes, SUBSTR(json_data, 1, 200) AS preview
  FROM SAMPLE_DATA_JSON
  ORDER BY inserted_at DESC
  FETCH FIRST 5 ROWS ONLY;
  ```
  Replace `SAMPLE_DATA_JSON` with `"your_schema".SAMPLE_DATA_JSON` if you set `DB2_SCHEMA`. You should see the latest timestamp, the CLOB length, and the start of the JSON.

## Troubleshooting

### 404 Not Found on login

If you see `290404 (08001): 404 Not Found`, the **account identifier or region** is wrong. Snowflake’s format depends on the region.

1. **Get the exact value from Snowflake** (most reliable):
   - Log in at [app.snowflake.com](https://app.snowflake.com).
   - Open the **account selector** (top left) → **View account details**.
   - In the dialog, open the **Config File** or **Connectors/Drivers** tab and copy the `account` value. Use that as `SNOWFLAKE_ACCOUNT` in `.env`.
   - Preferred format is **org-account** (e.g. `myorg-myaccount`). Legacy format is **locator.region** or **locator.region.aws**.

2. **If you only have the account locator** (e.g. `abc12345`), use the right format for your region:
   - **US East (N. Virginia)** – most trials: `abc12345.us-east-1` (no `.aws`).
   - **US East (Ohio)**: `abc12345.us-east-2.aws`.
   - **US West (Oregon)**: `abc12345` only.

3. **If you used `us-east-2.aws` and still get 404**, your account may be in **N. Virginia** instead. In `.env` set:
   ```bash
   SNOWFLAKE_ACCOUNT=your_locator.us-east-1
   ```
   (no `.aws` for N. Virginia.)

## Add to GitHub

1. **Create a new repository** on [GitHub](https://github.com/new): choose a name (e.g. `python-snowflake`), leave it empty (no README or .gitignore).

2. **Commit and push** from this project:
   ```bash
   git add .
   git commit -m "Initial commit: Snowflake on AWS, Pydantic, test schema"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/python-snowflake.git
   git push -u origin main
   ```
   Replace `YOUR_USERNAME` and `python-snowflake` with your GitHub username and repo name. Use the SSH URL (e.g. `git@github.com:YOUR_USERNAME/python-snowflake.git`) if you use SSH keys.
