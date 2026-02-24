-- Test schema for Snowflake (AWS).
-- Can be run manually in Snowflake or is applied by snowflake_client.create_test_schema().

CREATE DATABASE IF NOT EXISTS TEST_DB;
CREATE SCHEMA IF NOT EXISTS TEST_DB.TEST_SCHEMA;

CREATE OR REPLACE TABLE TEST_DB.TEST_SCHEMA.SAMPLE_DATA (
    id INTEGER,
    name VARCHAR(100),
    value NUMBER(10,2),
    created_at TIMESTAMP_NTZ
);

INSERT INTO TEST_DB.TEST_SCHEMA.SAMPLE_DATA (id, name, value, created_at)
VALUES
    (1, 'Alpha', 100.50, CURRENT_TIMESTAMP()),
    (2, 'Beta', 200.75, CURRENT_TIMESTAMP()),
    (3, 'Gamma', 300.00, CURRENT_TIMESTAMP());
