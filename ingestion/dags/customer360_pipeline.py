# =============================================================================
# CUSTOMER360 INTELLIGENCE PLATFORM
# Airflow DAG: Daily Pipeline Orchestration
# Runs dbt staging models -> mart models -> audit logging
# =============================================================================

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

default_args = {
    "owner": "customer360",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

DBT_PROJECT_DIR = "/opt/airflow/scripts/dbt_project"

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
        """Record this run in the audit tables: row counts per mart plus a run summary.

        Runs only after dbt run and dbt test have both succeeded, so a row here
        means the marts were rebuilt and passed their tests.
        """
        import json
        import os

        import psycopg2

        mart_schema = os.getenv("DBT_TARGET_SCHEMA", "staging")
        marts = ["customer_health", "churn_risk", "recommended_actions"]

        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "postgres"),
            port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.getenv("DB_NAME", "customer360"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "customer360"),
        )
        try:
            with conn, conn.cursor() as cur:
                counts = {}
                for table in marts:
                    cur.execute(f'SELECT COUNT(*) FROM "{mart_schema}"."{table}"')
                    counts[table] = cur.fetchone()[0]
                    cur.execute(
                        "INSERT INTO audit.row_counts (schema_name, table_name, row_count) "
                        "VALUES (%s, %s, %s)",
                        (mart_schema, table, counts[table]),
                    )

                dag_run = context["dag_run"]
                cur.execute(
                    """
                    INSERT INTO audit.pipeline_runs
                        (pipeline_name, source_system, status, rows_loaded,
                         started_at, completed_at, run_metadata)
                    VALUES (%s, %s, %s, %s, %s, NOW(), %s)
                    """,
                    (
                        "customer360_pipeline",
                        "airflow",
                        "success",
                        sum(counts.values()),
                        dag_run.start_date,
                        json.dumps({"run_id": dag_run.run_id, "mart_row_counts": counts}),
                    ),
                )
            print(f"Logged run {context['dag_run'].run_id}: {counts}")
        finally:
            conn.close()

    log_run = PythonOperator(
        task_id="log_pipeline_run",
        python_callable=log_pipeline_run,
    )

    run_staging_models >> run_mart_models >> run_dbt_tests >> log_run