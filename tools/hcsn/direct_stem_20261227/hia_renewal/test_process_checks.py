"""Data-only gates over declared interval fixtures and retained real native prefixes."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from . import qualify_state_router_process as qualification
from .native_renewal import QualificationError, durable_json, exception_record
from .process_checks import overlap_gate, prefix_readback
from .process_reference import archive_files, parameters
from .state_router_session import FunctionalVersion

CASE = "registered-continuation-v1/runs/03_native_atomic_batch/"


class ProcessChecksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = archive_files(os.environ["HEPTA_PROCESS_REFERENCE_ARCHIVE"])
        cls.old_qualification = json.loads(cls.files[CASE+"QUALIFICATION.json"])
        records = [json.loads(line) for line in cls.files[CASE+"EVENTS.jsonl"].splitlines()]
        versions, pending = {}, {}
        batches = [dict(worker_responses=[None,None]) for _ in range(128)]
        for record in records:
            kind,data = record["kind"],record["data"]
            if kind == "version":
                fields = data["fields"]
                value = FunctionalVersion(fields["contract_identity"],fields["generation"],
                                          fields["parent_identity"],parameters(fields["parameters"]))
                if value.identity != data["identity"]:
                    raise ArithmeticError("recorded native version identity")
                versions[value.identity] = value
            elif kind == "worker_request":
                pending[data["slot"]] = data
            elif kind == "worker_returned":
                request = pending.pop(data["slot"])
                task,slot = request["location"]["transition"],data["slot"]
                batches[task]["worker_responses"][slot] = dict(task=task,slot=slot,result=data["returned"])
        if pending or len(versions)!=65 or any(item is None for b in batches for item in b["worker_responses"]):
            raise ArithmeticError("recorded native batch is incomplete")
        cls.identities = SimpleNamespace(new_versions=versions)
        cls.batches = batches

    def setUp(self):
        self.temporary = None
        root = os.environ.get("HEPTA_PROCESS_CHECK_CASES")
        if root:
            self.directory = Path(root)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(new_native_FFI_calls=0,new_reference_Cell_evaluations=0,processes_spawned=0,
            interval_fixture_is_not_an_observed_run=True,
            old_native_source_commit="d4239110ae9cbb0659f112e21c1156caa4b7cb5c")

    def tearDown(self):
        durable_json(self.directory/"CASE.json",self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def intervals(self,positive=False):
        batches = []
        for k in range(128):
            second = 15 if positive and k==0 else 20
            responses = [dict(slot=0,work_start_ns=10,work_end_ns=20),
                         dict(slot=1,work_start_ns=second,work_end_ns=30)]
            batches.append(dict(task=k,worker_responses=responses,
                                overlap_ns=5 if positive and k==0 else 0))
        return SimpleNamespace(batches=batches)

    def test_zero_overlap_fixture_is_a_failed_observation_gate(self):
        with self.assertRaisesRegex(QualificationError,"no naturally observed main process work overlap") as caught:
            overlap_gate(self.intervals())
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_positive_interval_fixture_preserves_limited_claim(self):
        self.assertTrue(qualification.PARALLEL_PROTOCOL.endswith("PARALLEL_PROTOCOL.json"))
        observed = overlap_gate(self.intervals(True))
        self.assertEqual(observed["positive_overlap_batches"],1)
        self.assertEqual(observed["sum_worker_work_intersections_ns"],5)
        self.assertFalse(observed["native_instruction_overlap_claim"])
        self.assertFalse(observed["training_speedup_claim"])
        self.evidence["fixture_gate_result"] = observed

    def test_two_messages_from_one_slot_cannot_form_interval_pair(self):
        pool = self.intervals(True)
        pool.batches[0]["worker_responses"][1]["slot"] = 0
        with self.assertRaisesRegex(QualificationError,"main interval identity") as caught:
            overlap_gate(pool)
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_intersection_value_must_equal_returned_clock_interval(self):
        pool = self.intervals(True)
        pool.batches[0]["overlap_ns"] = 6
        with self.assertRaisesRegex(QualificationError,"intersection readback") as caught:
            overlap_gate(pool)
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def recorded_pool(self,subdir):
        directory = self.directory/subdir
        directory.mkdir()
        for slot in (0,1):
            target = directory/str(slot)
            target.mkdir()
            (target/"NATIVE_RETURNS.jsonl").write_bytes(
                self.files[CASE+f"workers/{slot}/NATIVE_RETURNS.jsonl"])
        return SimpleNamespace(output=directory,owner=self.old_qualification["final_snapshot"]["owner_label"],
                               batches=deepcopy(self.batches),slots=[])

    def test_entire_existing_native_prefix_is_read_without_new_invocation(self):
        pool = self.recorded_pool("unchanged_original_bytes")
        reports = []
        for slot,item in enumerate(self.old_qualification["native_returns"]):
            reports.append(prefix_readback(pool,slot,item["retention"],256,
                                            "scientific_checks_completed",self.identities))
        self.assertEqual(sum(item["actual_scalar_returns"] for item in reports),512)
        self.evidence.update(reused_old_scalar_returns_checked=512,
            readback_reports=reports,old_invocations_are_not_new_work=True)

    def test_changed_retained_native_byte_refuses_prefix_claim(self):
        pool = self.recorded_pool("changed_copy")
        file = pool.output/"0/NATIVE_RETURNS.jsonl"
        changed = bytearray(file.read_bytes())
        changed[-1] ^= 1
        file.write_bytes(changed)
        with self.assertRaisesRegex(QualificationError,"reference frozen bytes differ") as caught:
            prefix_readback(pool,0,self.old_qualification["native_returns"][0]["retention"],256,
                            "scientific_checks_completed",self.identities)
        self.evidence.update(expected_refusal=exception_record(caught.exception),
                             original_archive_unchanged=True)


if __name__=="__main__":
    unittest.main()
