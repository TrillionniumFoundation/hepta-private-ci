"""Read the actual first main artifacts; no Cell, exponential, process, or native execution."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch
import zipfile

from . import native_renewal, run_state_router_process_suite as suite, state_router
from .native_renewal import QualificationError, durable_json, exception_record
from .process_reference import frozen_bytes
from .semantic_storage import encoded, read_trace, write_trace

OLD_SOURCE = "7ffa72b513ad05dc38b872f08d0aab4eba1fbf08"
ARCHIVE_SHA = "80d0ac9b72d037727f2d6e2d994dc60a2f9d52d5cbbea59fad2e4f064e55bcaf"
ARCHIVE_BYTES = 9046140
CASE = "registered-v1/runs/00_main/"
OLD_RUNNER = "tools/hcsn/direct_stem_20261227/hia_renewal/run_state_router_process_suite.py"


class ActualProcessReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(os.environ["HEPTA_PROCESS_FIRST_RUN_ARCHIVE"])
        raw = frozen_bytes(path,ARCHIVE_BYTES,ARCHIVE_SHA,16*1024*1024)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if (len(entries)!=102 or len({x.filename for x in entries})!=102
                    or sum(x.file_size for x in entries)>64*1024*1024):
                raise ValueError("actual first-run complete archive bound")
            cls.files = {x.filename:archive.read(x) for x in entries}
        manifest = json.loads(cls.files["MANIFEST.json"])
        if set(cls.files)!=set(manifest["files"])|{"MANIFEST.json"}:
            raise ValueError("actual first-run inventory")
        for name,item in manifest["files"].items():
            body = cls.files[name]
            if len(body)!=item["bytes"] or hashlib.sha256(body).hexdigest()!=item["sha256"]:
                raise ValueError("actual first-run member differs")
        cls.failure = json.loads(cls.files["registered-v1/SUITE_FAILURE.json"])
        if (cls.failure["passed"] is not False or cls.failure["source_commit"]!=OLD_SOURCE
                or cls.failure["unattempted_cases"]!=["missing","duplicate","timeout"]):
            raise ValueError("preserved original failed suite")
        cls.old_source = cls.files["source/"+OLD_RUNNER]

    def setUp(self):
        self.temporary = None
        path = os.environ.get("HEPTA_PROCESS_READBACK_CASES")
        if path:
            self.directory = Path(path)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.actual = self.directory/"actual_main"
        self.actual.mkdir()
        for name,raw in self.files.items():
            if name.startswith(CASE) and (name[len(CASE):]=="QUALIFICATION.json"
                    or name[len(CASE):].startswith("SEMANTIC.")):
                (self.actual/name[len(CASE):]).write_bytes(raw)
        self.process = dict(self.failure["processes"][0],case_output=str(self.actual))
        self.forbidden_calls = []
        self.evidence = dict(archive_sha256=ARCHIVE_SHA,archive_bytes=ARCHIVE_BYTES,
            original_main_source_commit=OLD_SOURCE,original_suite_passed=False,
            original_main_child_passed=True,original_main_scalar_returns_read_as_data=512,
            data_only_readback=True,new_native_calls=0,new_Cell_evaluations=0,
            new_exponential_evaluations=0,new_processes=0,
            path_rebased_for_copy=True,old_source_sha256=hashlib.sha256(self.old_source).hexdigest())
        self.guards = contextlib.ExitStack()
        def forbidden(*args,**kwargs):
            self.forbidden_calls.append("forbidden_model_or_process_call")
            raise AssertionError("actual-data readback must not execute a model or process")
        for target,name in ((native_renewal.NativeRenewal,"__init__"),(state_router,"prepared_version"),
                            (state_router,"evaluate"),(state_router,"exp_bounds"),(subprocess,"Popen")):
            self.guards.enter_context(patch.object(target,name,forbidden))

    def tearDown(self):
        self.guards.close()
        self.evidence["forbidden_execution_attempts"] = self.forbidden_calls
        durable_json(self.directory/"CASE.json",self.evidence)
        self.assertEqual(self.forbidden_calls,[])
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_original_inspector_rejects_the_actual_successful_main(self):
        old = types.ModuleType(suite.__package__+"._recorded_original_runner")
        old.__package__ = suite.__package__
        old.__file__ = "archive/source/"+OLD_RUNNER
        (self.directory/"ORIGINAL_RUNNER.py").write_bytes(self.old_source)
        exec(compile(self.old_source,old.__file__,"exec"),old.__dict__)
        with self.assertRaisesRegex(QualificationError,"process semantic and natural overlap gates") as caught:
            old.inspect_case(self.process,OLD_SOURCE)
        self.evidence["original_inspector_expected_refusal"] = exception_record(caught.exception)

    def test_fixed_inspector_reads_full_actual_trace_and_both_digests(self):
        checked = suite.inspect_case(self.process,OLD_SOURCE)
        self.assertEqual(checked["semantic_entries"],388)
        self.assertEqual(checked["actual_native_scalar_returns"],512)
        self.assertEqual(checked["actual_independent_integer_checks"],256)
        self.assertEqual(checked["logical_bytes"],631847)
        self.assertEqual(checked["logical_sha256"],
            "9ed7d5cc28f154024560bf0cf46f4efed16878431584c8b2ce0acd6656185f61")
        self.assertEqual(checked["semantic_index_bytes"],1170)
        self.assertEqual(checked["semantic_index_sha256"],
            "8f9e3a2cca05657f1531d7c8efb99039cb53aef943af19f10aa0ff7295985e86")
        self.assertNotEqual(checked["logical_sha256"],checked["semantic_index_sha256"])
        self.evidence["posthoc_inspector_readback"] = checked
        self.evidence["original_suite_relabelled_successful"] = False

    def test_changed_logical_value_with_valid_new_shards_still_refuses(self):
        logical,_ = read_trace(self.actual/"SEMANTIC.json")
        changed = json.loads(encoded(logical))
        self.assertEqual(changed["entries"][-1]["kind"],"terminal")
        changed["entries"][-1]["data"]["snapshot"]["state"][0] += 1
        variant = self.directory/"changed_logical"
        variant.mkdir()
        write_trace(variant,changed)
        (variant/"QUALIFICATION.json").write_bytes(self.files[CASE+"QUALIFICATION.json"])
        with self.assertRaisesRegex(QualificationError,"process semantic and natural overlap gates") as caught:
            suite.inspect_case(dict(self.process,case_output=str(variant)),OLD_SOURCE)
        self.evidence.update(synthetic_data_only_corruption=True,
            actual_source_files_unchanged=True,expected_refusal=exception_record(caught.exception),
            changed_logical_sha256=hashlib.sha256(encoded(changed)).hexdigest())


if __name__ == "__main__":
    unittest.main()
