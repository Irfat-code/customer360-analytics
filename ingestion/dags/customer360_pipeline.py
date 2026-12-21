# =============================================================================
# CUSTOMER360 INTELLIGENCE PLATFORM
# Airflow DAG: Daily Pipeline Orchestration
# Runs dbt staging models -> mart models -> tests -> audit logging.
# Every run, successful or failed, is recorded in the audit schema
# (see ingestion/dags/c360_audit.py and monitoring/README.md).
# =============================================================================

import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

import c360_audit

DBT_PROJECT_DIR = "/opt/airflow/scripts/dbt_project"
DBT_TARGET_DIR = "/tmp/dbt_target"          # dbt writes run_results.json here
MART_SCHEMA = os.getenv("DBT_TARGET_SCHEMA", "staging")


def record_failure(context):
    """on_failure_callback: log the failed run, the failing task and any test results."""
    ti = context["task_instance"]
    conn = c360_audit.connect()
    try:
        c360_audit.record_run(
            conn,
            status="failed",
            run_id=context["dag_run"].run_id,
            started_at=context["dag_run"].start_date,
            mart_schema=MART_SCHEMA,
            target_dir=DBT_TARGET_DIR,
            error_message=f"{ti.task_id}: {context.get('exception')}"[:2000],
        )
    finally:
        conn.close()


default_args = {
    "owner": "customer360",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": record_failure,   # fires once a task has used up its retries
}

with DAG(
    dag_id="customer360_pipeline",
    description="Daily Customer360 Intelligence Platform pipeline",
    default_args=default_args,
    schedule_interval="@daily",
    start_date=datetime(2026, 6, 1),
    catchup=False,
    tags=["customer360", "dbt", "production"],
) as dag:

    run_staging_models = BashOperator(
        task_id="run_staging_models",
        bash_command=(
            "cd /opt/airflow/scripts/dbt_project && "
            "dbt run --select staging --profiles-dir /opt/airflow/scripts "
            "--log-path /tmp/dbt_logs --target-path /tmp/dbt_target"
        ),
    )

    run_mart_models = BashOperator(
        task_id="run_mart_models",
        bash_command=(
            "cd /opt/airflow/scripts/dbt_project && "
            "dbt run --select marts --profiles-dir /opt/airflow/scripts "
            "--log-path /tmp/dbt_logs --target-path /tmp/dbt_target"
        ),
    )

    run_dbt_tests = BashOperator(
        task_id="run_dbt_tests",
        bash_command=(
            "cd /opt/airflow/scripts/dbt_project && "
            "dbt test --profiles-dir /opt/airflow/scripts "
            "--log-path /tmp/dbt_logs --target-path /tmp/dbt_target"
        ),
    )

    def log_pipeline_run(**context):
        """Record the successful run: mart row counts, run summary and every test result."""
        conn = c360_audit.connect()
        try:
            audit_id = c360_audit.record_run(
                conn,
                status="success",
                run_id=context["dag_run"].run_id,
                started_at=context["dag_run"].start_date,
                mart_schema=MART_SCHEMA,
                target_dir=DBT_TARGET_DIR,
            )
            print(f"Recorded run {context['dag_run'].run_id} as audit.pipeline_runs id {audit_id}")
        finally:
            conn.close()

    log_run = PythonOperator(
        task_id="log_pipeline_run",
        python_callable=log_pipeline_run,
    )

    run_staging_models >> run_mart_models >> run_dbt_tests >> log_run