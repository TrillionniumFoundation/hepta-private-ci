"""Finite host integration tests; all page execution is an explicit Python fixture.

No HIA service, compiler, model, live owner, archived fault injection or remote
process is invoked. Fixture outputs remain under one new output directory.
"""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "candidate"))
from owner_metadata_v2 import OwnerRejected, wire
from cost_owner import CostedF32Owner, _CostRawOwner
from f32_page import reference
from safetensors_scope_v1 import SCHEMA, inspect_container, validate_scope, admit_write_set
from whole_container_owner_v1 import WholeContainerCostOwner, DECISION_SCHEMA

OUTPUT = None
POLICY = {"schema": "hepta.wsp.transaction-cost-contract.v2", "max_pages": 6,
          "max_native_calls": 6, "max_total_cpu_ms": 15000, "max_host_cpu_ms": 5000,
          "max_total_wall_ms": 20000, "per_page_wall_ms": 500,
          "cleanup_reserve_ms": 5000, "host_cleanup_cpu_ms": 10}
LEASE = {"id": "EXPLICIT-PYTHON-FIXTURE-NOT-AN-HIA-LEASE", "generation": "0",
         "artifact": {"id": "fixture-code", "sha256": "a" * 64}}


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def fixture():
    header = {"__metadata__": {"purpose": "finite-host-integration-fixture"},
              "prefix": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]},
              "model.scorer.1.A": {"dtype": "F32", "shape": [4, 768], "data_offsets": [4, 12292]},
              "suffix": {"dtype": "F32", "shape": [2], "data_offsets": [12292, 12300]}}
    encoded = wire(header)
    encoded += b" " * (-len(encoded) % 8)
    raw_header = struct.pack("<Q", len(encoded)) + encoded
    start = len(raw_header) + 4
    before = raw_header + struct.pack("<I", 0x40000000) + struct.pack("<3072I", *([0x3f800000] * 3072)) + struct.pack("<2I", 0, 0x80000000)
    after = before[:start] + struct.pack("<3072I", *([0x3f800001] * 3072)) + before[start + 12288:]
    edits = [[i, 0x3f800000, 0x3f800001] for i in range(3072)]
    scope = {"schema": SCHEMA, "execution_scope": "isolated_immutable_artifact",
             "word_count": 3072, "shape": [4, 768], "tensor_name": "model.scorer.1.A",
             "parent_sha256": pin(before)["sha256"], "candidate_sha256": pin(after)["sha256"],
             "container_bytes": len(before), "write_set_sha256": pin(wire(edits))["sha256"],
             "header_sha256": pin(raw_header)["sha256"],
             "non_target_sha256": pin(before[:start] + before[start + 12288:])["sha256"],
             "target_start": start, "target_end": start + 12288,
             "storage_radius_f64_le": "0000000000005040",
             "source_plan_sha256": "1" * 64, "planning_evidence_sha256": "2" * 64,
             "storage_factor_policy": "exact_f32_storage_only",
             "effective_parent_policy": "not_evaluated_by_this_owner",
             "behavior_policy": "not_qualified", "production_applied": False,
             "stage_request_key": "3" * 64, "inverse_request_key": "4" * 64}
    return before, after, edits, scope


class ReferenceBackend:
    """Named test double. A fixture receipt is never an actual HIA observation."""
    def __init__(self):
        self.artifacts = {}
        self.log = []
        self.cap = None
        self.observe = None

    def put(self, raw, kind, metadata):
        ref = {"id": "fixture-" + str(len(self.artifacts)), **pin(raw)}
        self.artifacts[ref["id"]] = (bytes(raw), deepcopy(ref), kind, deepcopy(metadata))
        return ref

    def read(self, ref):
        raw, original, _, _ = self.artifacts[ref["id"]]
        if wire(ref) != wire(original):
            raise AssertionError("fixture reference identity changed")
        return raw

    @contextmanager
    def limited(self, milliseconds):
        assert self.cap is None and type(milliseconds) is int and milliseconds > 0
        self.cap = milliseconds
        try:
            yield
        finally:
            self.cap = None

    def invoke(self, lease, function, arguments):
        assert self.cap is not None and function == "wsp_f32_page_stage_v1"
        if self.observe is not None:
            self.observe()
        raw = bytes.fromhex(arguments[0]["bytes_hex"])
        code, output = reference(raw, arguments[1]["byte_length"])
        result = {"termination_confirmed": True, "status": "returned", "values": [code],
                  "artifact": deepcopy(lease["artifact"]), "generation": lease["generation"],
                  "buffers": [
                      {"argument": 0, "kind": "readbuf", "artifact": self.put(raw, "fixture-input", {})},
                      {"argument": 1, "kind": "mutbuf", "artifact": self.put(output, "fixture-output", {})}],
                  "test_fixture_only": True, "real_native_execution": False}
        self.log.append({"native_calls": 1, "child_cpu_ns": 0, "timeout_ms": self.cap,
                         "fixture_receipt_not_native_measurement": True})
        return result


class ContainerQualification(unittest.TestCase):
    def setUp(self):
        self.root = OUTPUT / self._testMethodName
        self.root.mkdir(mode=0o700)
        self.before, self.after, self.edits, self.scope = fixture()
        self.backend = ReferenceBackend()
        self.owner = None
        self.trusted = set()

    def tearDown(self):
        if self.owner is not None:
            self.owner.close()

    def create(self, *, policy=None, scope=None):
        def validator(raw):
            if pin(raw)["sha256"] not in self.trusted:
                raise OwnerRejected("E_TEST_UNTRUSTED", "test source not admitted")
            return json.loads(raw)
        self.owner = WholeContainerCostOwner(self.root / "owner.sqlite3", self.backend,
            quality_validator=validator, cost_contract=policy or POLICY,
            container_scope=scope or self.scope)
        return self.owner.initialize(self.backend.put(self.before, "fixture-parent", {}))

    def stage(self, head, edits=None, **kw):
        return self.owner.stage(self.scope["stage_request_key"], head, LEASE,
                                self.edits if edits is None else edits,
                                candidate_sha256=self.scope["candidate_sha256"], **kw)

    def decision(self, **overrides):
        d = {"schema": DECISION_SCHEMA, "container_contract_id": pin(wire(self.scope))["sha256"],
             "parent_sha256": self.scope["parent_sha256"], "candidate_sha256": self.scope["candidate_sha256"],
             "write_set_sha256": self.scope["write_set_sha256"],
             "planning_evidence_sha256": self.scope["planning_evidence_sha256"],
             "accepted": False, "evaluation_complete": False,
             "reason": "NO_SCIENTIFIC_QUALITY_ACCEPTANCE", "production_applied": False,
             **overrides}
        raw = wire(d)
        self.trusted.add(pin(raw)["sha256"])
        return self.backend.put(raw, "explicit-unqualified-fixture", {})

    def refusal(self, code, fn):
        with self.assertRaises(OwnerRejected) as caught:
            fn()
        self.assertEqual(code, caught.exception.code)

    def test_01_full3072_single_cost_forward_and_inverse(self):
        head = self.create()
        seen = []
        self.backend.observe = lambda: seen.append((deepcopy(self.owner.inspect()),
            deepcopy(self.owner.budget_status(self.scope["stage_request_key"]))))
        staged = self.stage(head)
        self.assertEqual(self.backend.read(staged["candidate_artifact"]), self.after)
        self.assertEqual(staged["head"]["artifact"], head["artifact"])
        self.assertEqual(staged["storage_gate"]["delta_squared_integer"], str(3072 << 252))
        self.assertEqual(len(staged["pages"]), 3)
        decision = self.decision()
        restored = self.owner.reject_unqualified(self.scope["inverse_request_key"], staged["head"], decision)
        self.assertEqual(self.backend.read(restored["inverse_artifact"]), self.before)
        self.assertEqual(restored["head"]["generation"], 0)
        self.assertEqual(restored["head"]["epoch"], 2)
        self.assertEqual(restored["head"]["artifact"], head["artifact"])
        self.assertFalse(restored["model_quality_admitted"])
        self.assertFalse(restored["effective_parent_evaluated"])
        self.assertFalse(restored["production_applied"])
        budget = self.owner.budget_status(self.scope["stage_request_key"])
        self.assertEqual(budget["planned_forward_pages"], 3)
        self.assertEqual(budget["planned_forward_calls"], 3)
        self.assertEqual(budget["pages_charged"], 6)
        self.assertEqual(budget["native_calls_charged"], 6)
        self.assertEqual(budget["status"], "complete")
        self.assertEqual(len(self.backend.log), 6)
        for sequence, (observed, charged) in enumerate(seen, start=1):
            self.assertEqual(observed["artifact"], head["artifact"])
            self.assertEqual(observed["generation"], 0)
            self.assertEqual(charged["pages_charged"], sequence)
            self.assertEqual(charged["calls"][-1]["outcome"], "intent")
        self.assertEqual(self.stage(head), staged)
        self.assertEqual(self.owner.reject_unqualified(self.scope["inverse_request_key"], staged["head"], decision), restored)
        self.assertEqual(len(self.backend.log), 6)
        (self.root / "FIXTURE_COMPLETED.json").write_bytes(wire({"stage": staged,
            "inverse": restored, "budget": budget, "real_hia_calls": 0}) + b"\n")

    def test_02_header_duplicate_and_overlapping_extent(self):
        body = b'{"x":{},"x":{}}'
        bad = struct.pack("<Q", len(body)) + body + b"\0" * 16
        self.refusal("E_WSP_CONTAINER", lambda: inspect_container(bad, "x", [4, 768]))
        length = struct.unpack_from("<Q", self.before)[0]
        header = json.loads(self.before[8:8 + length])
        header["suffix"]["data_offsets"] = [12288, 12296]
        encoded = wire(header)
        bad = struct.pack("<Q", len(encoded)) + encoded + self.before[8 + length:]
        self.refusal("E_WSP_CONTAINER", lambda: inspect_container(bad, self.scope["tensor_name"], [4, 768]))

    def test_03_partial_write_set_refused_before_effect(self):
        head = self.create()
        self.refusal("E_WSP_CONTAINER_WRITE_SET", lambda: self.stage(head, self.edits[:1024]))
        self.assertEqual(self.owner.inspect(), head)
        self.assertEqual(self.backend.log, [])

    def test_04_nonedited_byte_change_refused(self):
        altered = bytearray(self.before)
        altered[-1] ^= 1
        self.refusal("E_WSP_CONTAINER_IDENTITY",
                     lambda: admit_write_set(bytes(altered), self.edits, self.scope))

    def test_05_old_word_and_candidate_pin_refused(self):
        head = self.create()
        bad = deepcopy(self.edits)
        bad[-1][1] ^= 2
        self.refusal("E_WSP_CONTAINER_CAS", lambda: self.stage(head, bad))
        self.refusal("E_WSP_CONTAINER_SCOPE", lambda: self.owner.stage(self.scope["stage_request_key"],
            head, LEASE, self.edits, candidate_sha256="f" * 64))
        self.assertEqual(self.backend.log, [])

    def test_06_whole_inverse_budget_reserved_before_first_page(self):
        head = self.create(policy={**POLICY, "max_pages": 5})
        self.refusal("E_WSP_COST_PREFLIGHT", lambda: self.stage(head))
        self.assertEqual(self.owner.inspect(), head)
        self.assertEqual(self.backend.log, [])
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM cost_transactions").fetchone()[0], 0)

    def test_07_exact_storage_budget_independent_from_BA(self):
        scope = {**self.scope, "storage_radius_f64_le": struct.pack("<d", 2.0 ** -30).hex()}
        head = self.create(scope=scope)
        self.refusal("E_WSP_STORAGE_BUDGET", lambda: self.stage(head))
        self.assertEqual(self.backend.log, [])

    def test_08_no_quality_acceptance_or_fabricated_completion(self):
        head = self.create()
        self.refusal("E_WSP_CONTAINER_NO_ACCEPT", lambda: self.owner.decide("ignored", head, {}))
        staged = self.stage(head)
        wrong = self.decision(accepted=True, evaluation_complete=True)
        self.refusal("E_WSP_CONTAINER_DECISION", lambda: self.owner.reject_unqualified(
            self.scope["inverse_request_key"], staged["head"], wrong))
        self.assertEqual(len(self.backend.log), 3)
        self.assertEqual(self.owner.inspect(), staged["head"])
        self.refusal("E_WSP_REQUEST_CONFLICT", lambda: self.owner.reject_unqualified(
            self.scope["inverse_request_key"], staged["head"], self.decision()))
        self.assertEqual(len(self.backend.log), 3)

    def test_09_typed_generation_CAS_and_shape(self):
        head = self.create()
        self.refusal("E_WSP_STALE", lambda: self.stage({**head, "generation": 0.0}))
        bad = {**self.scope, "shape": [4.0, 768]}
        self.refusal("E_WSP_CONTAINER_SCOPE", lambda: validate_scope(bad))
        self.assertEqual(self.backend.log, [])

    def test_10_existing_owner_never_opened_or_adopted(self):
        path = self.root / "retained.sqlite3"
        raw = b"retained-owner-not-a-new-namespace"
        path.write_bytes(raw)
        self.refusal("E_WSP_CONTAINER_NAMESPACE", lambda: WholeContainerCostOwner(path, self.backend,
            quality_validator=json.loads, cost_contract=POLICY, container_scope=self.scope))
        self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["retained.sqlite3"])

    def test_11_new_key_cannot_reset_completed_transaction(self):
        head = self.create()
        staged = self.stage(head)
        restored = self.owner.reject_unqualified(self.scope["inverse_request_key"], staged["head"], self.decision())
        prior = deepcopy(self.owner.budget_status(self.scope["stage_request_key"]))
        self.refusal("E_WSP_CONTAINER_SCOPE", lambda: self.owner.stage("5" * 64, restored["head"], LEASE,
            self.edits, candidate_sha256=self.scope["candidate_sha256"]))
        self.assertEqual(self.owner.budget_status(self.scope["stage_request_key"]), prior)
        self.assertEqual(len(self.backend.log), 6)

    def test_12_old_factory_and_planning_default_are_preserved(self):
        owner = CostedF32Owner(self.root / "legacy-fixture.sqlite3", self.backend,
                              quality_validator=json.loads, cost_contract=POLICY)
        try:
            self.assertIs(type(owner.raw), _CostRawOwner)
            self.assertEqual(owner._planning_word_count({"byte_length": 16384}), 4096)
            self.assertEqual(owner._plan({"byte_length": 16384}, [[0, 0, 1]], "buffer"),
                             (1, 1, 2000000000))
            self.assertEqual(self.backend.log, [])
        finally:
            owner.close()


def main():
    global OUTPUT
    if len(sys.argv) != 2:
        raise SystemExit("one new absolute output directory required")
    OUTPUT = Path(sys.argv[1])
    if not OUTPUT.is_absolute():
        raise SystemExit("absolute output directory required")
    OUTPUT.mkdir(mode=0o700, parents=False, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    # Outer wall control belongs to the frozen launcher. The reused cost owner
    # must have exclusive access to its original ITIMER_REAL/ITIMER_PROF timers.
    source_paths = [Path(__file__).resolve(), *sorted((HERE / "candidate").glob("*.py")),
                    HERE / "candidate" / "f32_page.hepta"]
    before = {str(p): pin(p.read_bytes()) for p in source_paths}
    start, cpu = time.monotonic(), time.process_time()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ContainerQualification)
    names = [case.id() for case in suite]
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    log = stream.getvalue().encode()
    (OUTPUT / "finite_tests.stdout").write_bytes(log)
    after = {str(p): pin(p.read_bytes()) for p in source_paths}
    report = {"schema": "hepta.wsp.container-host-functional-qualification.v1",
              "passed": result.wasSuccessful(), "tests_run": result.testsRun,
              "exact_test_names": names, "failures": len(result.failures), "errors": len(result.errors),
              "sources_before": before, "sources_after": after, "sources_unchanged": before == after,
              "test_output": pin(log), "cpu_seconds": time.process_time() - cpu,
              "wall_seconds": time.monotonic() - start, "real_hia_calls": 0,
              "real_native_calls": 0, "model_calls": 0, "production_writes": 0,
              "page_backend": "explicit_Python_reference_fixture_only",
              "scope": "12 finite host integration cases; not native qualification or model quality"}
    (OUTPUT / "RESULT.json").write_bytes(wire(report) + b"\n")
    print(json.dumps({"passed": report["passed"], "tests_run": report["tests_run"],
                      "result": str(OUTPUT / "RESULT.json"), "real_native_calls": 0}))
    return 0 if report["passed"] and report["sources_unchanged"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
