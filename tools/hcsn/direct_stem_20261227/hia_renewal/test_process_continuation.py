"""Actual old-source binding and stopping controls; no new Cell or native calls."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from . import native_renewal, run_state_router_process_continuation as continuation, state_router
from .native_renewal import QualificationError, durable_json, exception_record


class ProcessContinuationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Path(os.environ["HEPTA_PROCESS_FIRST_RUN_ARCHIVE"])
        cls.reference = Path(os.environ["HEPTA_PROCESS_REFERENCE_ARCHIVE"])
        cls.files = continuation.original_files(cls.archive)
        cls.old_sources = json.loads(cls.files["source/FROZEN_SOURCE.json"])["files"]
        cls.root = Path(continuation.__file__).resolve().parents[4]

    def setUp(self):
        self.temporary = None
        root = os.environ.get("HEPTA_PROCESS_CONTINUATION_CASES")
        if root:
            self.directory = Path(root)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.attempts = []
        self.evidence = dict(new_native_calls=0,new_Cell_evaluations=0,new_reference_calls=0,
            new_processes=0,original_main_rerun=False,original_main_source=continuation.OLD_SOURCE,
            original_suite_passed=False,archive_sha256=continuation.OLD_SHA)
        self.guards = contextlib.ExitStack()
        def forbidden(*args,**kwargs):
            self.attempts.append("forbidden_model_or_process_call")
            raise AssertionError("continuation controls must not execute Cell/native/process work")
        for target,name in ((native_renewal.NativeRenewal,"__init__"),(state_router,"prepared_version"),
                            (state_router,"evaluate"),(state_router,"exp_bounds"),(subprocess,"Popen")):
            self.guards.enter_context(patch.object(target,name,forbidden))

    def tearDown(self):
        self.guards.close()
        self.evidence["forbidden_execution_attempts"] = self.attempts
        durable_json(self.directory/"CASE.json",self.evidence)
        self.assertEqual(self.attempts,[])
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_actual_main_and_all_63_unchanged_source_files_bind(self):
        result = continuation.read_original_main(self.archive,self.root,self.directory/"readback")
        self.assertEqual(len(result["original_source_files"]),64)
        self.assertEqual(len(result["unchanged_original_source_files"]),63)
        self.assertEqual(result["old_main_check"]["actual_native_scalar_returns"],512)
        self.assertEqual(result["old_main_check"]["semantic_entries"],388)
        self.assertEqual(result["old_main_check"]["logical_bytes"],631847)
        self.assertFalse(result["original_suite_passed"])
        self.assertFalse(result["original_main_rerun"])
        self.assertTrue(result["original_main_child_passed"])
        self.evidence["actual_data_and_source_binding"] = result

    def test_actual_source_copy_with_one_changed_owner_byte_is_refused(self):
        copied = self.directory/"changed_source"
        copied.mkdir()
        for name in self.old_sources:
            path = copied/name
            path.parent.mkdir(parents=True,exist_ok=True)
            raw = ((self.root/name).read_bytes() if name==continuation.RUNNER
                   else self.files["source/"+name])
            path.write_bytes(raw)
        changed = copied/(continuation.PREFIX+"process_owner.py")
        original = changed.read_bytes()
        changed.write_bytes(original+b"\n# data-only source binding negative\n")
        with self.assertRaisesRegex(QualificationError,"reference file size or identity") as caught:
            continuation.read_original_main(self.archive,copied,self.directory/"must_not_publish")
        self.assertFalse((self.directory/"must_not_publish").exists())
        self.evidence.update(data_only_changed_source=True,expected_refusal=exception_record(caught.exception),
            source_path=continuation.PREFIX+"process_owner.py",
            original_sha256=hashlib.sha256(original).hexdigest(),
            changed_sha256=hashlib.sha256(changed.read_bytes()).hexdigest())

    def stopping_fixture(self,failed_position):
        attempted = []
        output = self.directory/"orchestration-fixture"
        files = {name:{} for name in set(self.old_sources)|continuation.ADDED}
        sources = dict(manifest=dict(files=files),manifest_sha256="f"*64)
        original = dict(original_source_files=self.old_sources,fixture_only=True,
                        actual_main_not_executed=True)

        def run_case(root,target,index,fault,commit,reference):
            attempted.append(fault)
            return dict(original_index=index,fault=fault,fixture_only=True,
                returncode=1 if index==failed_position+1 else 0,exception=None,
                case_output=str(target/"not_an_actual_case"))

        def inspect(process,commit):
            if process["returncode"]:
                raise QualificationError("fixture_probe_failure")
            return dict(fixture_only=True,actual_native_scalar_returns=2,
                        actual_independent_integer_checks=0,these_are_simulated_case_counts=True)

        def write_fixture(path,value):
            durable_json(path,dict(value,development_orchestration_fixture=True,
                source_and_old_main_binding_mocked=True,actual_new_native_calls=0,
                actual_new_Cell_evaluations=0,actual_case_and_worker_processes=0))

        with patch.object(continuation,"source_package",return_value=sources), \
             patch.object(continuation,"require_process_sources",return_value=None), \
             patch.object(continuation,"read_original_main",return_value=original), \
             patch.object(continuation,"run_case",side_effect=run_case), \
             patch.object(continuation,"inspect_case",side_effect=inspect), \
             patch.object(continuation,"durable_json",side_effect=write_fixture):
            with self.assertRaisesRegex(QualificationError,"fixture_probe_failure") as caught:
                continuation.run(output,"a"*40,self.archive,self.reference)
        failure = json.loads((output/"CONTINUATION_FAILURE.json").read_bytes())
        self.assertEqual(attempted,list(continuation.FAULTS[:failed_position+1]))
        self.assertEqual(failure["unattempted_faults"],list(continuation.FAULTS[failed_position+1:]))
        self.assertEqual(len(failure["completed_case_checks"]),failed_position)
        self.assertTrue(failure["failed_or_incomplete_case_work_unknown"])
        self.assertFalse(failure["original_suite_passed"])
        self.assertFalse(failure["original_main_rerun"])
        self.assertFalse((output/"CONTINUATION.json").exists())
        self.evidence.update(orchestration_fixture_only=True,attempted=attempted,
            unattempted=failure["unattempted_faults"],expected_refusal=exception_record(caught.exception),
            simulated_native_counts_not_actual_work=True)

    def test_first_unexpected_probe_failure_stops_both_remaining_probes(self):
        self.stopping_fixture(0)

    def test_second_unexpected_probe_failure_preserves_first_and_stops_last(self):
        self.stopping_fixture(1)


if __name__=="__main__":
    unittest.main()
