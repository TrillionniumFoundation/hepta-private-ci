"""Real saved-audit CE and report-boundary regressions; no model or archive replay."""
import contextlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).with_name("audit_saved_results.py")
SPEC = importlib.util.spec_from_file_location("saved_audit_under_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
REPORT_NAME = "SAVED_RESULTS_AUDIT.json"


@contextlib.contextmanager
def fixture(name):
    retained = os.environ.get("SAVED_AUDIT_TEST_FIXTURES")
    if retained:
        directory = Path(retained).resolve() / name
        directory.mkdir(parents=True, exist_ok=False, mode=0o700)
        yield directory
    else:
        with tempfile.TemporaryDirectory(prefix="saved-audit-") as directory:
            yield Path(directory)


def invoke(bundle, output):
    """Stub expensive historical audit only; execute the real CLI/report writer."""
    report = {
        "checks": 0,
        "check_groups": {},
        "unexpected_inconsistencies": [],
        "evaluations": {},
        "consistency_passed": True,
        "fixture_scope": "Report I/O only; no evidence validation or model execution.",
    }
    arguments = [str(SOURCE), "--bundle", str(bundle), "--output-dir", str(output)]
    error, status = None, None
    with mock.patch.object(sys, "argv", arguments), mock.patch.object(
        MODULE, "audit", return_value=report
    ) as audit_call, contextlib.redirect_stdout(io.StringIO()):
        try:
            status = MODULE.main()
        except Exception as caught:
            error = caught
    return report, audit_call, status, error


class SavedAuditRegressionTests(unittest.TestCase):
    def test_ordinary_uniform_loss_and_gradient(self):
        for label in (0, 3, 9):
            loss, gradient = MODULE.loss([0.0] * 10, label)
            self.assertAlmostEqual(loss, math.log(10), delta=1e-12)
            self.assertEqual(
                gradient, [0.1 - (index == label) for index in range(10)]
            )

    def test_uniform_loss_is_invariant_to_finite_common_offsets(self):
        for shift in (2.0**30, 2.0**54, 2.0**55, -(2.0**55)):
            for label in (0, 3, 9):
                loss, gradient = MODULE.loss([shift] * 10, label)
                self.assertAlmostEqual(
                    loss,
                    math.log(10),
                    delta=1e-12,
                    msg="CE06 saved-audit common-offset invariance",
                )
                self.assertEqual(
                    gradient, [0.1 - (index == label) for index in range(10)]
                )

    def test_fresh_external_report_is_written(self):
        with fixture("fresh_external_report") as directory:
            bundle, output = directory / "bundle", directory / "output"
            bundle.mkdir()
            report, call, status, error = invoke(bundle, output)
            self.assertIsNone(error)
            self.assertEqual(status, 0)
            call.assert_called_once_with(bundle.resolve(), None)
            self.assertEqual(
                json.loads((output / REPORT_NAME).read_text(encoding="utf-8")), report
            )
            self.assertEqual(list(bundle.iterdir()), [])

    def test_output_inside_bundle_is_rejected_before_audit(self):
        with fixture("immutable_bundle") as directory:
            bundle = directory / "bundle"
            output = bundle / "execution"
            output.mkdir(parents=True)
            original = output / REPORT_NAME
            original.write_bytes(b"immutable original report\n")
            before = original.read_bytes()
            _, call, _, error = invoke(bundle, output)
            self.assertIsInstance(
                error,
                ValueError,
                "AUDIT-OUTPUT-01 accepted a report write inside the immutable bundle",
            )
            call.assert_not_called()
            self.assertEqual(original.read_bytes(), before)

    def test_existing_external_report_is_not_overwritten(self):
        with fixture("existing_external_report") as directory:
            bundle, output = directory / "bundle", directory / "output"
            bundle.mkdir()
            output.mkdir()
            target = output / REPORT_NAME
            target.write_bytes(b"previous complete audit report\n")
            before = target.read_bytes()
            _, call, _, error = invoke(bundle, output)
            self.assertIsInstance(
                error,
                FileExistsError,
                "AUDIT-OUTPUT-01 overwrote an existing external audit report",
            )
            call.assert_not_called()
            self.assertEqual(target.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
