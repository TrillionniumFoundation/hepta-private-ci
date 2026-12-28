"""Replay retained real semantic fixtures; detect a changed word without new Cell work."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from .native_renewal import durable_json
from .run_state_router_native_suite import compare_trace_files


class HybridSuiteTraceTests(unittest.TestCase):
    def setUp(self):
        source = os.environ.get("HEPTA_HYBRID_SUITE_TRACE_FIXTURES")
        if not source:
            raise RuntimeError("set HEPTA_HYBRID_SUITE_TRACE_FIXTURES to retained real qualifier fixture")
        self.source = Path(source)
        self.left, self.right = self.source/"first/SEMANTIC.json", self.source/"second/SEMANTIC.json"
        output = os.environ.get("HEPTA_HYBRID_SUITE_CASES")
        self.temporary = None
        if output:
            self.directory = Path(output)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(source_left=str(self.left), source_right=str(self.right),
                             native_FFI_calls=0, new_reference_cell_evaluations=0)

    def tearDown(self):
        durable_json(self.directory/"CASE.json", self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_full_actual_fixture_trace_equality(self):
        comparison = compare_trace_files(self.left, self.right)
        self.evidence["comparison"] = comparison
        self.assertTrue(comparison["complete_semantic_objects_equal"])
        self.assertEqual(comparison["reference_entries"], comparison["native_entries"])
        self.assertIsNone(comparison["first_difference"])

    def test_one_changed_state_word_in_full_trace_is_detected(self):
        payload = json.loads(self.left.read_text())
        index = next(i for i, item in enumerate(payload["entries"]) if item["kind"] == "transition")
        before = payload["entries"][index]["data"]["next_state"][0]
        payload["entries"][index]["data"]["next_state"][0] = before+1
        altered = self.directory/"ALTERED_SEMANTIC.json"
        durable_json(altered, payload)
        comparison = compare_trace_files(altered, self.right)
        self.evidence.update(comparison=comparison, changed_word=dict(index=index, before=before, after=before+1))
        self.assertFalse(comparison["complete_semantic_objects_equal"])
        self.assertEqual(comparison["first_difference"]["index"], index)
        self.assertNotEqual(comparison["reference_sha256"], comparison["native_sha256"])


if __name__ == "__main__":
    unittest.main()
