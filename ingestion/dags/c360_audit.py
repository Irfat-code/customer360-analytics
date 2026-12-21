"""
Run auditing for the Customer360 pipeline.

Writes to the audit schema (infrastructure/postgres/init/04_audit_tables.sql):
  - audit.pipeline_runs          one row per DAG run, success or failure
  - audit.row_counts             row count of each mart after a successful run
  - audit.data_quality_results   every dbt test result, linked to its run

Kept free of Airflow imports so it can be unit tested (tests/test_c360_audit.py)
and called from CI against a real Postgres.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

MARTS = ["customer_health", "churn_risk", "recommended_actions"]


def connect():
    import psycopg2

    return psycopg2.connect(
        host=os.getenv("DB_HOST", "postgres"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "customer360"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "customer360"),
    )


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def parse_test_results(target_dir: str | Path, since: datetime | None = None) -> list[dict]:
    """Read dbt's run_results.json (and manifest.json for model names).

    Returns one dict per test. Returns [] if the files are missing, aren't from a
    `dbt test` invocation, or are older than `since` (left over from an earlier run).
    """
    target = Path(target_dir)
    results_file = target / "run_results.json"
    if not results_file.exists():
        return []
    run_results = json.loads(results_file.read_text())

    generated = _parse_time(run_results.get("metadata", {}).get("generated_at"))
    if since is not None and generated is not None:
        since_utc = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
        if generated < since_utc:
            return []

    nodes = {}
    manifest_file = target / "manifest.json"
    if manifest_file.exists():
        nodes = json.loads(manifest_file.read_text()).get("nodes", {})

    tests = []
    for r in run_results.get("results", []):
        uid = r.get("unique_id", "")
        if not uid.startswith("test."):
            continue
        node = nodes.get(uid, {})
        model_uid = node.get("attached_node") or next(
            (n for n in node.get("depends_on", {}).get("nodes", []) if n.startswith("model.")), None)
        tests.append({
            "table_name": model_uid.split(".")[-1] if model_uid else None,
            "test_name": node.get("name") or uid.split(".")[2],
            "status": r.get("status"),
            "rows_failed": r.get("failures") or 0,
            "details": {"unique_id": uid, "message": r.get("message"),
                        "execution_time": r.get("execution_time")},
        })
    return tests


def mart_row_counts(cur, schema: str, marts: list[str] = MARTS) -> dict:
    counts = {}
    for table in marts:
        cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
        counts[table] = cur.fetchone()[0]
    return counts


def record_run(conn, *, status: str, run_id: str, started_at: datetime | None,
               mart_schema: str = "staging", target_dir: str | Path = "/tmp/dbt_target",
               error_message: str | None = None) -> int:
    """Write one pipeline run, its mart row counts (on success) and its test results.

    Returns the new audit.pipeline_runs id.
    """
    tests = parse_test_results(target_dir, since=started_at)
    tests_failed = sum(1 for t in tests if t["status"] in ("fail", "error"))

    with conn, conn.cursor() as cur:
        counts = mart_row_counts(cur, mart_schema) if status == "success" else {}

        cur.execute(
            """
            INSERT INTO audit.pipeline_runs
                (pipeline_name, source_system, status, rows_loaded, rows_rejected,
                 started_at, completed_at, error_message, run_metadata)
            VALUES (%s, %s, %s, %s, %s, %s, NOW(), %s, %s)
            RETURNING id
            """,
            (
                "customer360_pipeline", "airflow", status,
                sum(counts.values()) if counts else None,
                sum(t["rows_failed"] for t in tests) if tests else None,
                started_at, error_message,
                json.dumps({"run_id": run_id, "mart_row_counts": counts,
                            "tests_run": len(tests), "tests_failed": tests_failed}),
            ),
        )
        audit_id = cur.fetchone()[0]

        for table, n in counts.items():
            cur.execute(
                "INSERT INTO audit.row_counts (schema_name, table_name, row_count) VALUES (%s, %s, %s)",
                (mart_schema, table, n),
            )
        for t in tests:
            cur.execute(
                """
                INSERT INTO audit.data_quality_results
                    (run_id, table_name, test_name, status, rows_failed, details)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (audit_id, t["table_name"], t["test_name"], t["status"], t["rows_failed"],
                 json.dumps(t["details"])),
            )
    return audit_id
