"""Publication and exact-solver checks for retained four-cell qualifications."""
from contextlib import redirect_stderr
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import qualify_circuit_mixer as qualification
from .circuit_mixer import Q, INITIAL_STATE, circuit_version, identity_peers


class QualificationTests(unittest.TestCase):
    def test_existing_output_is_untouched_before_backend_creation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root/"keep"
            marker.write_bytes(b"original evidence")
            with patch.object(qualification, "NativeRenewal") as backend:
                with self.assertRaises(FileExistsError):
                    qualification.qualify(root, "native")
                backend.assert_not_called()
            self.assertEqual(marker.read_bytes(), b"original evidence")
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["keep"])

    def test_failed_backend_retains_exact_poisoned_pending_snapshot(self):
        class CrashReference:
            calls = 0

            def step(self, state, coefficients, *, location):
                raise RuntimeError("injected-circuit-test-backend")

        with TemporaryDirectory() as directory:
            output = Path(directory)/"failed"
            with patch.object(qualification, "IntegerReference", return_value=CrashReference()):
                with redirect_stderr(io.StringIO()):
                    with self.assertRaisesRegex(RuntimeError, "injected-circuit-test-backend"):
                        qualification.qualify(output, "integer")
            failure = json.loads((output/"FAILURE.json").read_text())
            owner = failure["owner_snapshot"]
            self.assertFalse(failure["passed"])
            self.assertTrue(owner["poisoned"])
            self.assertEqual(owner["transition"], 0)
            self.assertEqual(owner["state"], list(INITIAL_STATE))
            self.assertEqual(owner["active"]["affine"]["generation"], 0)
            self.assertEqual(owner["staged"]["affine"]["generation"], 1)
            self.assertIsNone(failure["model_tokens"])
            self.assertFalse(failure["external_costs_complete"])
            events = (output/"EVENTS.jsonl").read_bytes()
            self.assertEqual(hashlib.sha256(events).hexdigest(), failure["events"]["sha256"])
            records = [json.loads(line) for line in events.splitlines()]
            self.assertEqual(records[-1]["kind"], "failed")
            self.assertTrue(any(row["kind"] == "transition_request" for row in records))
            self.assertFalse(any(row["kind"] == "transition" for row in records))
            self.assertFalse((output/"QUALIFICATION.json").exists())

    def test_exact_eight_dimensional_solver_matches_uncoupled_closed_forms(self):
        version = circuit_version(identity_peers())
        expected = []
        for cell in version.cells:
            db, g, rb, da, ra = cell.coefficients
            ready = F(ra, Q-da)
            expected.extend(((g*ready+rb)/(Q-db), ready))
        self.assertEqual(qualification.fixed_point(version), tuple(expected))
        coupled = circuit_version(qualification.frozen_plan()[-1]["peers"])
        self.assertNotEqual(qualification.fixed_point(coupled), tuple(expected))


if __name__ == "__main__":
    unittest.main()
