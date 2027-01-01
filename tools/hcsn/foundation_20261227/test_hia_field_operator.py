"""Independent finite native parity and field-approximation qualification."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import tempfile
import unittest

import numpy as np

try:
    from .hia_field_operator import HIAQ24Lerp, HIAFieldTable, NATIVE_SHA256, Q24
except ImportError:
    from hia_field_operator import HIAQ24Lerp, HIAFieldTable, NATIVE_SHA256, Q24


METRICS = {}


class HIAFieldQualification(unittest.TestCase):
    def test_native_exact_integer_values(self):
        workload = json.loads((Path(__file__).parent / "hia/workload.json").read_text())
        native = HIAQ24Lerp()
        count = 0
        for case in workload["cases"]:
            if case["expected"]["status"] != "returned":
                continue
            a, b, t = case["arguments"]
            expected = (a * (Q24 - t) + b * t) // Q24
            self.assertEqual(case["expected"]["values"], [expected])
            self.assertEqual(native(a, b, t), expected)
            count += 1
        self.assertEqual(count, 189)
        self.assertEqual(native.native_calls, count)
        METRICS["native_return_cases"] = count
        METRICS["integer_mismatches"] = 0

    def test_invalid_calls_rejected_before_native(self):
        native = HIAQ24Lerp()
        cases = [(Q24 + 1, 0, 0), (0, Q24 + 1, 0), (0, 0, Q24 + 1),
                 (-1, 0, 0), (0, -1, 0), (0, 0, -1),
                 (1.0, 0, 0), (True, 0, 0), (np.bool_(False), 0, 0)]
        for values in cases:
            with self.assertRaises((ValueError, TypeError)):
                native(*values)
        self.assertEqual(native.native_calls, 0)
        METRICS["wrapper_rejected_cases"] = len(cases)

    def test_changed_binary_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "changed.so"
            target.write_bytes(b"changed HIA artifact")
            with self.assertRaisesRegex(ValueError, "identity differs"):
                HIAQ24Lerp(target)
        METRICS["changed_binary_rejected"] = True

    def test_held_out_real_fields(self):
        table = HIAFieldTable()
        rng = np.random.default_rng(20261228)
        boundaries = rng.uniform(table.lo, table.hi, 1000)
        fractions = rng.uniform(-0.1, 1.1, 1000)
        x = boundaries + fractions * (table.upper - boundaries)
        expected_call, expected_risk = table.bank.channels(x, boundaries)
        before = table.native.native_calls
        observed = np.asarray([table.channels(xx, bb) for xx, bb in zip(x, boundaries)])
        errors = np.abs(observed - np.column_stack((expected_call, expected_risk)))
        self.assertEqual(table.native.native_calls - before, 6000)
        self.assertLessEqual(float(errors[:, 0].max()), 0.0002)
        self.assertLessEqual(float(errors[:, 1].max()), 0.00005)
        self.assertTrue(np.all((observed >= 0) & (observed <= 1)))
        for b in (table.lo, table.hi):
            c0, _ = table.channels(b - 1, b)
            c1, _ = table.channels(table.upper + 1, b)
            self.assertEqual(c0, 0)
            self.assertEqual(c1, 1)
        METRICS["field_queries"] = len(x)
        METRICS["field_max_absolute_error"] = dict(call=float(errors[:, 0].max()),
                                                   risk=float(errors[:, 1].max()))
        METRICS["field_mean_absolute_error"] = dict(call=float(errors[:, 0].mean()),
                                                    risk=float(errors[:, 1].mean()))
        METRICS["field_profile"] = table.describe()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(HIAFieldQualification))
    receipt = {"schema": "hepta.hcsn.hia-suboperator.qualification.v1",
               "observed_at": datetime.now(timezone.utc).isoformat(),
               "passed": result.wasSuccessful(), "tests": result.testsRun,
               "failures": len(result.failures), "errors": len(result.errors),
               "python": platform.python_version(), "platform": platform.platform(),
               "numpy": np.__version__, "native_sha256": NATIVE_SHA256,
               "metrics": METRICS,
               "scope": "finite native integer and approximate field checks only",
               "independent_native_refinement_proved": False,
               "full_hcsn_native": False, "runtime_slot_changed": False}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
