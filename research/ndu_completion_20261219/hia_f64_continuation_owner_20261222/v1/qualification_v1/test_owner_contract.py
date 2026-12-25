# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Planned host-state unit cases. FakeBackend is NOT HIA/native/model evidence."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile
import unittest
from owner_metadata_v2 import OwnerRejected, wire
from bias_owner import F64BiasOwner, GATES, TENSOR
from host_backend import EXPONENT, finite_word

ONE, TWO = 0x3ff0000000000000, 0x4000000000000000
POLICY = dict(schema="ndu.hia.f64-word-budget.v1", max_lifetime_call_slots=128,
              transaction_wall_ns=60_000_000_000, cleanup_reserve_ns=5_000_000_000)


class FakeBackend:
    def __init__(self):
        self.objects, self.calls, self.fail_on, self.wrong_on = {}, [], None, None
        self.lease = dict(id="fixture-lease", slot="fixture", generation=1,
                          artifact=dict(id="fixture-code", sha256="a"*64, uri="fixture://code"))
        self.cap_ms = 1

    def inspect(self):
        return 1

    def put(self, raw, kind, metadata):
        digest = sha256(raw).hexdigest()
        self.objects[digest] = raw
        return dict(id=digest, sha256=digest, uri="fixture://" + digest)

    def read(self, reference):
        return self.objects[reference["sha256"]]

    def invoke_word(self, expected, observed, replacement, *, observe):
        self.calls.append((expected, observed, replacement))
        if len(self.calls) == self.fail_on:
            raise RuntimeError("injected unknown native outcome")
        value = replacement if expected == observed and finite_word(observed) and finite_word(replacement) else EXPONENT
        if len(self.calls) == self.wrong_on:
            value = EXPONENT
        receipt = dict(result=dict(status="returned", values=[value], termination_confirmed=True,
                                   generation=1, artifact=self.lease["artifact"]),
                       host_call_wall_ns=1, native_cpu_ns=None, retained_call_cap_ms=1)
        observe(receipt)
        return value, receipt


class OwnerCases(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "owner.sqlite"
        self.backend = FakeBackend()
        self.validator = lambda raw: json.loads(raw)
        self.owner = F64BiasOwner(self.database, self.backend,
                                 quality_validator=self.validator, cost_contract=POLICY)
        raw = struct.pack("<64Q", *([ONE]*64))
        artifact = self.backend.put(raw, "fixture-parent", {})
        binding = dict(schema="ndu.f64-bias-binding.v1", tensor_name=TENSOR,
                       dtype="f64le", shape=[64], model_identity_sha256="1"*64,
                       unchanged_roles_sha256="2"*64, continuation_sha256="3"*64,
                       quality_contract_sha256="4"*64, validator_source_sha256="5"*64)
        self.parent = self.owner.initialize(artifact, binding)

    def tearDown(self):
        self.owner.close()
        self.temp.cleanup()

    def stage(self, key="stage", edits=None):
        expected = self.owner.ready_snapshot()
        edits = [[0, ONE, TWO]] if edits is None else edits
        values = list(struct.unpack("<64Q", self.backend.read(expected["artifact"])))
        for i, _, value in edits:
            values[i] = value
        digest = sha256(struct.pack("<64Q", *values)).hexdigest()
        return self.owner.stage(key, expected, edits, candidate_sha256=digest)

    def decision(self, stage, gate=None):
        gates = {name: name != gate for name in GATES}
        data = dict(schema="ndu.verified-bias-decision.v1", gates=gates, accepted=all(gates.values()),
                    parent_sha256=stage["parent"]["artifact"]["sha256"],
                    candidate_sha256=stage["candidate_artifact"]["sha256"],
                    parent_model_sha256="1"*64, candidate_model_sha256="6"*64,
                    unchanged_roles_sha256="2"*64, candidate_continuation_sha256="7"*64,
                    quality_contract_sha256="4"*64, validator_source_sha256="5"*64,
                    evaluation_complete=True, streams_complete=True, manifests_complete=True,
                    source_inputs_unchanged=True, model_restored=True, outer_exit_code=0,
                    child_exit_code=0, actual_linear_calls=1, actual_linear_macs=288)
        return data

    def decide(self, stage, gate=None, key="decision"):
        data = self.decision(stage, gate)
        artifact = self.backend.put(wire(data), "synthetic-decision", {})
        return self.owner.decide(key, stage["head"], artifact), artifact

    def test_accept_is_snapshot_only(self):
        staged = self.stage()
        self.assertEqual(staged["head"]["artifact"], self.parent["artifact"])
        result, _ = self.decide(staged)
        self.assertEqual(result["head"]["generation"], 1)
        self.assertEqual(result["head"]["artifact"], staged["candidate_artifact"])
        self.assertFalse(result["production_applied"])
        self.assertEqual(len(self.backend.calls), 1)
        self.assertEqual(result["cost"]["reserved_call_slots"], 2)

    def test_each_of_five_false_gates_retains_parent(self):
        for index, gate in enumerate(sorted(GATES)):
            with self.subTest(gate=gate):
                staged = self.stage("stage-" + str(index))
                result, _ = self.decide(staged, gate, "decision-" + str(index))
                self.assertEqual(result["head"]["artifact"], self.parent["artifact"])
                self.assertTrue(result["complete_parent_restored"])
                self.assertEqual(result["cost"]["completed"], 2)
        self.assertEqual(len(self.backend.calls), 10)

    def test_signed_zero_words_are_not_collapsed(self):
        staged = self.stage(edits=[[0, ONE, 1 << 63]])
        raw = self.backend.read(staged["candidate_artifact"])
        self.assertEqual(struct.unpack_from("<Q", raw)[0], 1 << 63)

    def test_four_bad_write_sets_do_not_invoke(self):
        bad = [[[0, ONE, EXPONENT]], [[0, ONE, ONE]],
               [[0, ONE, TWO], [0, ONE, TWO]], [[1, ONE, TWO], [0, ONE, TWO]]]
        for edits in bad:
            with self.subTest(edits=edits), self.assertRaises(OwnerRejected):
                self.owner.stage("bad", self.parent, edits, candidate_sha256="b"*64)
        self.assertEqual(self.backend.calls, [])
        self.assertEqual(self.owner.ready_snapshot(), self.parent)

    def test_typed_head_mismatch_does_not_invoke(self):
        head = {**self.parent, "generation": False}
        candidate = struct.pack("<64Q", TWO, *([ONE]*63))
        with self.assertRaises(OwnerRejected):
            self.owner.stage("typed", head, [[0, ONE, TWO]],
                             candidate_sha256=sha256(candidate).hexdigest())
        self.assertEqual(self.backend.calls, [])

    def test_key_conflict_does_not_reinvoke(self):
        self.stage()
        with self.assertRaises(OwnerRejected):
            self.owner.stage("stage", self.parent, [[1, ONE, TWO]], candidate_sha256="b"*64)
        self.assertEqual(len(self.backend.calls), 1)

    def test_unknown_retained_across_reopen(self):
        self.backend.fail_on = 1
        with self.assertRaises(RuntimeError):
            self.stage()
        self.owner.close()
        self.owner = F64BiasOwner(self.database, self.backend,
                                 quality_validator=self.validator, cost_contract=POLICY)
        with self.assertRaises(OwnerRejected):
            self.owner.ready_snapshot()
        candidate = struct.pack("<64Q", TWO, *([ONE]*63))
        with self.assertRaises(OwnerRejected):
            self.owner.stage("stage", self.parent, [[0, ONE, TWO]],
                             candidate_sha256=sha256(candidate).hexdigest())
        self.assertEqual(len(self.backend.calls), 1)
        self.assertEqual(self.owner.ledger.report("stage")["calls"][0]["state"], "intent")

    def test_inverse_unknown_preserves_parent_and_pending(self):
        staged = self.stage()
        self.backend.fail_on = 2
        with self.assertRaises(RuntimeError):
            self.decide(staged, next(iter(sorted(GATES))))
        self.assertEqual(self.owner.inspect()["artifact"], self.parent["artifact"])
        self.assertEqual(self.owner.inspect()["candidate_artifact"], staged["candidate_artifact"])
        with self.assertRaises(OwnerRejected):
            self.owner.ready_snapshot()
        self.assertEqual(len(self.backend.calls), 2)

    def test_complete_replay_does_not_revalidate_or_invoke(self):
        staged = self.stage()
        result, reference = self.decide(staged)
        def unavailable(_):
            raise RuntimeError("evidence service unavailable")
        self.owner.quality_validator = unavailable
        self.assertEqual(self.owner.decide("decision", staged["head"], reference), result)
        self.assertEqual(len(self.backend.calls), 1)

    def test_wrong_evidence_identity_cannot_adopt(self):
        staged = self.stage()
        data = self.decision(staged)
        data["parent_sha256"] = "f"*64
        ref = self.backend.put(wire(data), "bad-decision", {})
        with self.assertRaises(OwnerRejected):
            self.owner.decide("decision", staged["head"], ref)
        self.assertEqual(self.owner.inspect()["artifact"], self.parent["artifact"])
        self.assertEqual(len(self.backend.calls), 1)

    def test_bad_native_value_is_retained(self):
        self.backend.wrong_on = 1
        with self.assertRaises(OwnerRejected):
            self.stage()
        saved = self.owner.ledger.report("stage")
        self.assertEqual(saved["state"], "unknown")
        self.assertEqual(saved["calls"][0]["receipt"]["result"]["values"], [EXPONENT])
        self.assertEqual(self.owner.inspect()["artifact"], self.parent["artifact"])


    def test_both_direction_slots_reserved_before_any_call(self):
        policy = {**POLICY, "max_lifetime_call_slots": 2}
        database = Path(self.temp.name) / "small.sqlite"
        other = F64BiasOwner(database, self.backend,
                             quality_validator=self.validator, cost_contract=policy)
        try:
            parent = other.initialize(self.parent["artifact"], self.parent["tensor_binding"])
            data = struct.pack("<64Q", TWO, TWO, *([ONE]*62))
            with self.assertRaises(OwnerRejected):
                other.stage("small", parent, [[0, ONE, TWO], [1, ONE, TWO]],
                            candidate_sha256=sha256(data).hexdigest())
            self.assertEqual(self.backend.calls, [])
            self.assertEqual(other.inspect()["artifact"], parent["artifact"])
            with self.assertRaises(OwnerRejected):
                other.ready_snapshot()
        finally:
            other.close()

    def test_late_publication_is_fenced_before_unlock(self):
        original = self.owner.ledger.check_time
        def late(key):
            body = original(key)
            row = self.owner.db.execute("SELECT phase FROM operations WHERE request_key=?",
                                         (key,)).fetchone()
            if row is not None and row["phase"] == "complete":
                raise OwnerRejected("E_F64_DEADLINE", "injected post-commit deadline")
            return body
        self.owner.ledger.check_time = late
        with self.assertRaises(OwnerRejected):
            self.stage()
        self.assertEqual(self.owner.inspect()["state"], "unknown")
        self.assertEqual(self.owner.inspect()["artifact"], self.parent["artifact"])
        with self.assertRaises(OwnerRejected):
            self.owner.ready_snapshot()
        row = self.owner.db.execute("SELECT phase FROM operations WHERE request_key='stage'").fetchone()
        self.assertEqual(row["phase"], "unknown")


if __name__ == "__main__":
    unittest.main()
