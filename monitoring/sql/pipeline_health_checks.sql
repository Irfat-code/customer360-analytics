-- Pipeline health checks. Run in psql or save as Metabase questions
-- (a "Pipeline health" dashboard next to the Customer360 one).

-- 1. Did the latest run succeed, and how long did it take?
SELECT airflow_run_id, status, started_at, duration_minutes, rows_loaded, tests_run, tests_failed, error_message
FROM audit.v_run_history
LIMIT 1;

-- 2. Success rate and typical duration over the last 30 days
SELECT
    COUNT(*)                                                AS runs,
    COUNT(*) FILTER (WHERE status = 'success')              AS succeeded,
    COUNT(*) FILTER (WHERE status = 'failed')               AS failed,
    ROUND(AVG(duration_minutes), 1)                         AS avg_minutes
FROM audit.v_run_history
WHERE started_at >= NOW() - INTERVAL '30 days';

-- 3. Is any mart empty, or did its size change sharply since the previous run?
SELECT table_name, previous_count, latest_count, pct_change, check_status
FROM audit.v_row_count_changes
ORDER BY table_name;

-- 4. Which tests have failed recently, and how often?
SELECT table_name, test_name, COUNT(*) AS times_failed, MAX(run_started_at) AS last_failed
FROM audit.v_test_failures
WHERE run_started_at >= NOW() - INTERVAL '30 days'
GROUP BY table_name, test_name
ORDER BY times_failed DESC, last_failed DESC;

-- 5. Hours since the last successful run (alert if more than 26 for a daily pipeline)
SELECT ROUND(EXTRACT(EPOCH FROM (NOW() - MAX(completed_at))) / 3600.0, 1) AS hours_since_last_success
FROM audit.pipeline_runs
WHERE pipeline_name = 'customer360_pipeline' AND status = 'success';
