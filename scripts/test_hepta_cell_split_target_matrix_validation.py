from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from scripts import test_hepta_cell_split_target_matrix as original


MODULE = original.MODULE
PROVISIONAL_KEYS = (
    "schema",
    "authority",
    "sourceCommit",
    "workloadDigest",
    "workloadSourceDigest",
    "host",
    "cases",
)


def rebind_report(report: dict) -> None:
    provisional = {key: report[key] for key in PROVISIONAL_KEYS}
    observer = report["observer"]
    observer.update(
        sourceCommit=report["sourceCommit"],
        workloadDigest=report["workloadDigest"],
        reportDigest=MODULE.digest(provisional),
        metricsDigest=MODULE.digest(
            [
                {"caseId": row["caseId"], "metricsDigest": row.get("metricsDigest")}
                for row in report["cases"]
            ]
        ),
    )
    observer["receiptDigest"] = MODULE.digest(
        {key: value for key, value in observer.items() if key != "receiptDigest"}
    )
    report["reportDigest"] = MODULE.digest({**provisional, "observer": observer})


class OriginalMatrixRegressions(unittest.TestCase):
    """Run the preserved original cases through the current unittest lane."""

    def test_exact_matrix(self) -> None:
        original.test_matrix_is_exactly_sixteen_cases_with_unique_factor_tuples()

    def test_metric_receipt(self) -> None:
        original.test_measurement_receipt_requires_all_metrics_and_monotonic_quantiles()

    def test_blocked_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            original.test_dry_run_is_blocked_until_workload_and_observer_receipts_exist(
                Path(temporary)
            )

    def test_bounded_metrics(self) -> None:
        original.test_measurement_rejects_nonfinite_or_unbounded_counters()


class MatrixValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        metrics = {
            "p50Micros": 10,
            "p95Micros": 20,
            "p99Micros": 30,
            "throughputPerSecond": 100.0,
            "cpuMicros": 100,
            "rssBytes": 200,
            "communicationBytes": 300,
            "fsyncCount": 1,
            "lockWaitMicros": 2,
            "recoveryMicros": 3,
            "negativeMigrationQ32": 0,
        }
        self.report = {
            "schema": MODULE.SCHEMA,
            "authority": MODULE.AUTHORITY,
            "sourceCommit": "f" * 40,
            "workloadDigest": "a" * 64,
            "workloadSourceDigest": "a" * 64,
            "host": {"hostId": "validator-fixture", "platform": "test", "python": "3"},
            "cases": [
                {
                    **case,
                    "workloadDigest": "a" * 64,
                    "status": "measured",
                    "metrics": dict(metrics),
                    "metricsDigest": MODULE.digest(metrics),
                }
                for case in MODULE.matrix_cases()
            ],
            "observer": {"verified": True, "observerId": "fixture-observer"},
            "blockingCases": [],
            "status": "qualified",
        }
        rebind_report(self.report)

    def test_complete_bound_report_is_accepted(self) -> None:
        MODULE.validate_report(self.report)

    def test_duplicate_case_is_rejected_after_all_digests_are_rebound(self) -> None:
        self.report["cases"].append(copy.deepcopy(self.report["cases"][0]))
        rebind_report(self.report)
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_factor_drift_is_rejected_after_all_digests_are_rebound(self) -> None:
        self.report["cases"][0]["execution"] = "batch"
        rebind_report(self.report)
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_workload_source_drift_is_rejected_after_rebinding(self) -> None:
        self.report["workloadSourceDigest"] = "b" * 64
        rebind_report(self.report)
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_unbound_source_identity_is_rejected_after_rebinding(self) -> None:
        self.report["sourceCommit"] = "unbound"
        rebind_report(self.report)
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_observer_receipt_digest_is_verified(self) -> None:
        self.report["observer"]["receiptDigest"] = "0" * 64
        provisional = {key: self.report[key] for key in PROVISIONAL_KEYS}
        self.report["reportDigest"] = MODULE.digest(
            {**provisional, "observer": self.report["observer"]}
        )
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_report_digest_is_verified(self) -> None:
        self.report["reportDigest"] = "0" * 64
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_qualified_report_cannot_retain_blocking_cases(self) -> None:
        self.report["blockingCases"] = ["independent-observer"]
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)

    def test_unknown_report_status_is_rejected(self) -> None:
        self.report["status"] = "finished"
        with self.assertRaises(ValueError):
            MODULE.validate_report(self.report)


if __name__ == "__main__":
    unittest.main()
