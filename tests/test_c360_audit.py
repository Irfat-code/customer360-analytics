"""Unit tests for the run-audit logic (no Airflow or database needed)."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingestion" / "dags"))
import c360_audit  # noqa: E402

STARTED = datetime(2026, 12, 21, 11, 0, tzinfo=timezone.utc)


def write_target(tmp_path, generated_at="2026-12-21T11:05:00Z", results=None):
    results = results or [
        {"unique_id": "test.customer360.not_null_churn_risk_company_id.a1", "status": "pass", "failures": 0},
        {"unique_id": "test.customer360.accepted_values_churn_risk_churn_risk_category.b2",
         "status": "fail", "failures": 3, "message": "Got 3 results"},
        {"unique_id": "model.customer360.churn_risk", "status": "success"},   # not a test: ignored
    ]
    (tmp_path / "run_results.json").write_text(json.dumps(
        {"metadata": {"generated_at": generated_at}, "results": results}))
    (tmp_path / "manifest.json").write_text(json.dumps({"nodes": {
        "test.customer360.not_null_churn_risk_company_id.a1": {
            "name": "not_null_churn_risk_company_id", "attached_node": "model.customer360.churn_risk"},
        "test.customer360.accepted_values_churn_risk_churn_risk_category.b2": {
            "name": "accepted_values_churn_risk_churn_risk_category",
            "depends_on": {"nodes": ["model.customer360.churn_risk"]}},
    }}))
    return tmp_path


class FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def execute(self, sql, params=None):
        self.log.append((" ".join(sql.split()), params))

    def fetchone(self):
        last = self.log[-1][0]
        return (42,) if last.startswith("SELECT COUNT") else (7,)


class FakeConn:
    def __init__(self):
        self.log = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def cursor(self):
        return FakeCursor(self.log)


def inserts(conn, table):
    return [p for sql, p in conn.log if sql.startswith(f"INSERT INTO {table}")]


def test_parses_only_tests_and_maps_them_to_models(tmp_path):
    tests = c360_audit.parse_test_results(write_target(tmp_path), since=STARTED)
    assert [t["status"] for t in tests] == ["pass", "fail"]
    assert {t["table_name"] for t in tests} == {"churn_risk"}
    assert tests[1]["rows_failed"] == 3


def test_ignores_results_left_over_from_an_earlier_run(tmp_path):
    target = write_target(tmp_path, generated_at="2026-12-20T09:00:00Z")
    assert c360_audit.parse_test_results(target, since=STARTED) == []


def test_missing_results_file_is_not_an_error(tmp_path):
    assert c360_audit.parse_test_results(tmp_path, since=STARTED) == []


def test_successful_run_records_counts_summary_and_tests(tmp_path):
    conn = FakeConn()
    audit_id = c360_audit.record_run(conn, status="success", run_id="manual__1", started_at=STARTED,
                                     target_dir=write_target(tmp_path))
    assert audit_id == 7
    run = inserts(conn, "audit.pipeline_runs")[0]
    assert run[2] == "success" and run[3] == 42 * 3 and run[4] == 3
    assert json.loads(run[-1])["tests_failed"] == 1
    assert len(inserts(conn, "audit.row_counts")) == 3
    assert [p[0] for p in inserts(conn, "audit.data_quality_results")] == [7, 7]


def test_failed_run_records_error_and_skips_row_counts(tmp_path):
    conn = FakeConn()
    c360_audit.record_run(conn, status="failed", run_id="manual__2", started_at=STARTED,
                          target_dir=write_target(tmp_path), error_message="run_dbt_tests: exit 1")
    assert not any(sql.startswith("SELECT COUNT") for sql, _ in conn.log)
    run = inserts(conn, "audit.pipeline_runs")[0]
    assert run[2] == "failed" and run[3] is None and "run_dbt_tests" in run[6]
    assert len(inserts(conn, "audit.data_quality_results")) == 2
