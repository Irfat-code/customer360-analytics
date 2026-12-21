# Monitoring

Every pipeline run leaves an audit trail in the warehouse, and a set of views turns that trail into health checks: did the last run succeed, did any test fail, did a mart suddenly shrink.

## What gets recorded

The Airflow DAG calls [`ingestion/dags/c360_audit.py`](../ingestion/dags/c360_audit.py) at the end of every run, whether it succeeded or failed:

| Table | Written when | What it holds |
|---|---|---|
| `audit.pipeline_runs` | Every run | Status (`success` or `failed`), start and end time, rows loaded, the Airflow run ID, how many tests ran and failed, and for failures the task that failed and its error |
| `audit.row_counts` | Successful runs | Row count of each mart (`customer_health`, `churn_risk`, `recommended_actions`) |
| `audit.data_quality_results` | Every run that reached `dbt test` | Every dbt test result (pass, fail or error), the model it tests and the number of failing rows, linked to its run |

How it's wired:

- **On success,** the final task `log_pipeline_run` records the run.
- **On failure,** an `on_failure_callback` records it, once the failing task has used up its retries. If `dbt test` was the step that failed, its test results are still captured, so you can see exactly which test broke.
- dbt's `run_results.json` is only read if it was written during the current run, so results left over from a previous run are never attached to the wrong one.

## Monitoring views

Created by [`infrastructure/postgres/init/05_monitoring_views.sql`](../infrastructure/postgres/init/05_monitoring_views.sql):

| View | Shows |
|---|---|
| `audit.v_run_history` | Every run, newest first: status, duration, rows loaded, tests run and failed, error message |
| `audit.v_test_failures` | Every failed or errored test, with its table and run |
| `audit.v_row_count_changes` | Each mart's latest row count against the previous run, flagged `ALERT` if it's empty or changed by more than 20% |

## Health checks

[`sql/pipeline_health_checks.sql`](sql/pipeline_health_checks.sql) runs five checks:

1. Did the latest run succeed, and how long did it take?
2. Success rate and average duration over the last 30 days
3. Is any mart empty, or did its size change sharply?
4. Which tests have failed recently, and how often?
5. Hours since the last successful run (more than 26 means a daily run was missed)

```bash
psql -h localhost -U postgres -d customer360 -f monitoring/sql/pipeline_health_checks.sql   # password: customer360
```

Each check also works as a Metabase question. Together they make a "Pipeline health" dashboard next to the Customer360 one.

## Tested in CI

GitHub Actions builds the warehouse from scratch, records two audit runs from the real `dbt test` output, then runs the health checks. The latest run recorded 24 tests with 0 failures, and all three marts held steady at 200 rows (`ok`). The audit logic also has unit tests in [`tests/test_c360_audit.py`](../tests/test_c360_audit.py), covering successful and failed runs, stale results files and missing files.

## Not yet covered

- **Alert delivery.** Failures are recorded and queryable, but nothing pushes a message yet. The `on_failure_callback` is the natural place to add a Slack or email alert.
- **Source freshness.** The raw tables carry an `_ingested_at` timestamp, so dbt source freshness checks could warn when a source stops updating.
