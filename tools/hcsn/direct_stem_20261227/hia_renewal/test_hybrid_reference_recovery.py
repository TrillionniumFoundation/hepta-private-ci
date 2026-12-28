"""Recover only original data and refuse an altered archive before projection."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import hybrid_reference_recovery as recovery
from . import state_router as router
from .native_renewal import NativeRenewal, QualificationError, durable_json, exception_record
from .qualify_edit_admission import IntegerReference
from .semantic_storage import encoded, read_trace, write_trace


class HybridReferenceRecoveryTests(unittest.TestCase):
    def setUp(self):
        source = os.environ.get("HEPTA_HYBRID_FAILED_BUNDLE")
        if not source:
            raise RuntimeError("HEPTA_HYBRID_FAILED_BUNDLE must identify the retained original archive")
        self.bundle = Path(source)
        self.root = Path(__file__).resolve().parents[4]
        self.temporary = None
        destination = os.environ.get("HEPTA_HYBRID_RECOVERY_CASES")
        if destination:
            self.directory = Path(destination)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(original_archive_sha256=recovery.ARCHIVE_SHA,
            original_suite_passed=False, native_FFI_calls=0,
            new_Cell_evaluations=0, new_exponential_evaluations=0)

    def tearDown(self):
        durable_json(self.directory/"CASE.json", self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_all_original_events_and_values_recovered_without_model_calls(self):
        with patch.object(router, "evaluate", side_effect=AssertionError("new Cell forbidden")) as cell, \
             patch.object(router, "exp_bounds", side_effect=AssertionError("new exp forbidden")) as exp, \
             patch.object(NativeRenewal, "step", side_effect=AssertionError("native forbidden")) as native, \
             patch.object(IntegerReference, "step", side_effect=AssertionError("backend forbidden")) as backend:
            payload, receipt = recovery.recover_payload(self.bundle, self.root)
            publication = write_trace(self.directory, payload)
            returned, _ = read_trace(self.directory/"SEMANTIC.json")
            self.assertEqual(returned, payload)
            self.assertEqual(len(payload["entries"]), 644)
            self.assertEqual(len(encoded(payload)), 1111113)
            self.assertEqual(len(receipt["unchanged_original_source_files"]), 33)
            self.assertEqual(receipt["original_host_local_evaluations_in_counted_functions"], 1536)
            self.assertFalse(receipt["original_case_passed"])
            self.assertFalse(receipt["original_suite_passed"])
            for guard in (cell, exp, native, backend):
                guard.assert_not_called()
        self.evidence.update(recovery=receipt, publication=publication,
            model_entry_guards_called=0, recovered_values_sha256=hashlib.sha256(encoded(returned)).hexdigest())

    def test_changed_original_archive_rejected_without_publication(self):
        raw = bytearray(self.bundle.read_bytes())
        raw[len(raw)//2] ^= 1
        changed = self.directory/"CHANGED_ORIGINAL.zip"
        changed.write_bytes(raw)
        with self.assertRaisesRegex(QualificationError, "original archive SHA") as caught:
            recovery.recover_payload(changed, self.root)
        self.evidence["expected_refusal"] = exception_record(caught.exception)
        self.evidence["altered_archive_sha256"] = hashlib.sha256(raw).hexdigest()
        self.assertFalse((self.directory/"SEMANTIC.json").exists())


if __name__ == "__main__":
    unittest.main()
