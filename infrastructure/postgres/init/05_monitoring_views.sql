-- =============================================================================
-- CUSTOMER360 INTELLIGENCE PLATFORM
-- Monitoring views over the audit tables (see monitoring/README.md)
-- =============================================================================

-- Every run, newest first, with how long it took and how its tests went
CREATE OR REPLACE VIEW audit.v_run_history AS
SELECT
    r.id                                              AS audit_id,
    r.run_metadata ->> 'run_id'                       AS airflow_run_id,
    r.status,
    r.started_at,
    r.completed_at,
    ROUND(EXTRACT(EPOCH FROM (r.completed_at - r.started_at)) / 60.0, 1) AS duration_minutes,
    r.rows_loaded,
    (r.run_metadata ->> 'tests_run')::int             AS tests_run,
    (r.run_metadata ->> 'tests_failed')::int          AS tests_failed,
    r.error_message
FROM audit.pipeline_runs r
WHERE r.pipeline_name = 'customer360_pipeline'
ORDER BY r.started_at DESC;

-- Tests that failed or errored, with the run they belong to
CREATE OR REPLACE VIEW audit.v_test_failures AS
SELECT
    q.run_id                                          AS audit_id,
    r.started_at                                      AS run_started_at,
    q.table_name,
    q.test_name,
    q.status,
    q.rows_failed,
    q.details ->> 'message'                           AS message
FROM audit.data_quality_results q
JOIN audit.pipeline_runs r ON r.id = q.run_id
WHERE q.status IN ('fail', 'error')
ORDER BY r.started_at DESC, q.table_name, q.test_name;

-- Each mart's latest row count against the previous run; flags drops or jumps over 20%
CREATE OR REPLACE VIEW audit.v_row_count_changes AS
WITH ranked AS (
    SELECT
        schema_name,
        table_name,
        row_count,
        counted_at,
        LAG(row_count) OVER (PARTITION BY schema_name, table_name ORDER BY counted_at) AS previous_count,
        ROW_NUMBER()   OVER (PARTITION BY schema_name, table_name ORDER BY counted_at DESC) AS recency
    FROM audit.row_counts
)
SELECT
    schema_name,
    table_name,
    counted_at,
    previous_count,
    row_count                                         AS latest_count,
    ROUND(100.0 * (row_count - previous_count) / NULLIF(previous_count, 0), 1) AS pct_change,
    CASE
        WHEN previous_count IS NULL THEN 'first run'
        WHEN row_count = 0 THEN 'ALERT: table is empty'
        WHEN ABS(row_count - previous_count) > 0.2 * previous_count THEN 'ALERT: changed more than 20%'
        ELSE 'ok'
    END                                               AS check_status
FROM ranked
WHERE recency = 1;
