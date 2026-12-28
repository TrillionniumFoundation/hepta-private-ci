"""Independent random keyed oracle for the research memory API.

Values are external test data; no initializer or matching formula supplies the
oracle. These tests do not qualify native Memory ownership or semantic ability.
"""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .memory import MemoryBank, empty, load, put, query, revoke, save


class MemoryContractTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(2026122807)
        self.bank = empty()
        self.frontiers = {}
        self.oracle = {}
        self.keys = {}

    def write(self, name, *, scope="alpha", key=None, revision=1, expires_at=None):
        key = self.rng.uniform(-1, 1, 32).astype("<f4") if key is None else key
        value = self.rng.uniform(-0.8, 0.8, 32).astype("<f4")
        source_id = "external-source-" + name
        digest = hashlib.sha256(value.tobytes()).hexdigest()
        previous = self.bank
        self.bank, receipt = put(
            previous,
            memory_id=name,
            scope_id=scope,
            key32=key,
            value32=value,
            source_id=source_id,
            source_revision=revision,
            source_digest=digest,
            expires_at=expires_at,
            expected_generation=previous.generation,
            expected_digest=previous.digest,
        )
        self.frontiers[source_id] = {
            "source_revision": revision,
            "source_digest": digest,
        }
        self.oracle[name] = value.copy()
        self.keys[name] = np.array(key, copy=True)
        return receipt

    def read(self, name, *, scope="alpha", now=0, bank=None, frontiers=None):
        return query(
            self.bank if bank is None else bank,
            scope_id=scope,
            key32=self.keys[name],
            now=now,
            source_frontiers=self.frontiers if frontiers is None else frontiers,
        )

    def assert_payload(self, name, result):
        self.assertEqual(result["status"], "Hit", result)
        np.testing.assert_array_equal(
            np.asarray(result["value32"], dtype="<f4"),
            self.oracle[name],
        )

    def test_batch_of_unseen_external_payloads(self):
        for index in range(96):
            self.write(f"random-{index}")
        for name in self.oracle:
            with self.subTest(memory_id=name):
                self.assert_payload(name, self.read(name))
        unknown = self.rng.uniform(-1, 1, 32).astype("<f4")
        result = query(
            self.bank,
            scope_id="alpha",
            key32=unknown,
            now=0,
            source_frontiers=self.frontiers,
        )
        self.assertEqual(result["status"], "Miss")

    def test_each_correction_retains_every_other_payload(self):
        for index in range(12):
            self.write(f"record-{index}")
        for update in range(24):
            name = f"record-{update % 12}"
            old_bank = self.bank
            old_frontiers = dict(self.frontiers)
            old_value = self.oracle[name].copy()
            revision = old_frontiers["external-source-" + name]["source_revision"] + 1
            self.write(name, key=self.keys[name], revision=revision)
            original = self.read(name, bank=old_bank, frontiers=old_frontiers)
            np.testing.assert_array_equal(
                np.asarray(original["value32"], "<f4"), old_value
            )
            self.assertNotEqual(self.bank.digest, old_bank.digest)
            for other in self.oracle:
                self.assert_payload(other, self.read(other))

    def test_long_interference_and_cold_process_reload(self):
        for index in range(8):
            self.write(f"target-{index}")
        targets = {name: self.oracle[name].copy() for name in self.oracle}
        for index in range(256):
            self.write(f"distractor-{index}")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bank"
            save(self.bank, path)
            fixture = Path(folder) / "queries.json"
            fixture.write_text(
                json.dumps(
                    {
                        "keys": {name: self.keys[name].tolist() for name in targets},
                        "frontiers": self.frontiers,
                    }
                ),
                encoding="utf-8",
            )
            code = """
import json, sys
import numpy as np
from pathlib import Path
from tools.hcsn.episodic_memory_20261228.memory import load, query
bank = load(Path(sys.argv[1]))
fixture = json.loads(Path(sys.argv[2]).read_text())
rows = {}
for name, key in fixture['keys'].items():
    result = query(bank, scope_id='alpha', key32=np.array(key, dtype='<f4'),
                   now=0, source_frontiers=fixture['frontiers'])
    rows[name] = {'status': result['status'],
                  'value32': np.asarray(result['value32']).tolist()}
print(json.dumps({'digest': bank.digest, 'rows': rows}))
"""
            completed = subprocess.run(
                [sys.executable, "-c", code, str(path), str(fixture)],
                cwd=Path(__file__).resolve().parents[3],
                capture_output=True,
                text=True,
                timeout=30,
                check=True,
            )
            actual = json.loads(completed.stdout)
            self.assertEqual(actual["digest"], self.bank.digest)
            for name, expected in targets.items():
                self.assertEqual(actual["rows"][name]["status"], "Hit")
                np.testing.assert_array_equal(
                    np.asarray(actual["rows"][name]["value32"], "<f4"),
                    expected,
                )

    def test_same_key_in_other_scopes_is_isolated(self):
        self.write("alpha-record")
        self.write("beta-record", scope="beta", key=self.keys["alpha-record"])
        self.assert_payload("alpha-record", self.read("alpha-record"))
        self.assert_payload("beta-record", self.read("beta-record", scope="beta"))
        self.assertEqual(self.read("alpha-record", scope="absent")["status"], "Miss")

    def test_conflicting_current_values_abstain(self):
        self.write("first")
        self.write("conflict", key=self.keys["first"])
        result = self.read("first")
        self.assertEqual(result["status"], "Conflict")
        self.assertIsNone(result.get("value32"))

    def test_expiry_boundary_and_revocation(self):
        self.write("expiring", expires_at=10)
        self.assert_payload("expiring", self.read("expiring", now=9))
        self.assertEqual(self.read("expiring", now=10)["status"], "Expired")
        self.write("revocable")
        old = self.bank
        self.bank, receipt = revoke(
            old,
            memory_id="revocable",
            expected_generation=old.generation,
            expected_digest=old.digest,
        )
        result = self.read("revocable")
        self.assertEqual(result["status"], "Revoked")
        self.assertIsNone(result.get("value32"))
        self.assert_payload("revocable", self.read("revocable", bank=old))

    def test_absent_wrong_revision_or_digest_is_stale(self):
        self.write("known")
        source = "external-source-known"
        wrong_revision = {source: {**self.frontiers[source], "source_revision": 2}}
        wrong_digest = {source: {**self.frontiers[source], "source_digest": "0" * 64}}
        for frontiers in ({}, wrong_revision, wrong_digest):
            with self.subTest(frontiers=frontiers):
                result = self.read("known", frontiers=frontiers)
                self.assertEqual(result["status"], "Stale")
                self.assertIsNone(result.get("value32"))

    def test_stale_generation_and_digest_cannot_edit(self):
        original = self.bank
        self.write("present")
        before = self.bank.digest
        for generation, digest in (
            (original.generation, self.bank.digest),
            (self.bank.generation, original.digest),
        ):
            with self.subTest(generation=generation, digest=digest):
                with self.assertRaises(ValueError):
                    put(
                        self.bank,
                        memory_id="present",
                        scope_id="alpha",
                        key32=self.keys["present"],
                        value32=-self.oracle["present"],
                        source_id="external-source-present",
                        source_revision=2,
                        source_digest="1" * 64,
                        expected_generation=generation,
                        expected_digest=digest,
                    )
                with self.assertRaises(ValueError):
                    revoke(
                        self.bank,
                        memory_id="present",
                        expected_generation=generation,
                        expected_digest=digest,
                    )
                self.assertEqual(self.bank.digest, before)
                self.assert_payload("present", self.read("present"))

    def test_snapshot_damage_is_rejected(self):
        self.write("persisted")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bank"
            save(self.bank, path)
            restored = load(path)
            self.assert_payload("persisted", self.read("persisted", bank=restored))
            weights = path / "weights.npz"
            with np.load(weights, allow_pickle=False) as archive:
                tensors = {
                    name: np.array(archive[name], copy=True) for name in archive.files
                }
            tensors["V"][0, 0] = -tensors["V"][0, 0]
            np.savez(weights, **tensors)
            with self.assertRaises((ValueError, OSError)):
                load(path)

    def test_real_value_tensor_intervention_changes_recall(self):
        for index in range(4):
            self.write(f"weight-{index}")
        target = "weight-2"
        index = next(
            i for i, row in enumerate(self.bank.metadata) if row.memory_id == target
        )
        changed = self.bank.V.copy()
        changed[index] = -self.oracle[target]
        intervention = MemoryBank(
            self.bank.K,
            changed,
            self.bank.metadata,
            self.bank.generation,
            self.bank.parent_digest,
        )
        # A diagnostic counterfactual tensor is not a new trusted source fact.
        observed = self.read(target, bank=intervention)
        self.assertEqual(observed["status"], "Hit")
        np.testing.assert_array_equal(observed["value32"], -self.oracle[target])
        self.assertNotEqual(intervention.digest, self.bank.digest)
        self.assert_payload(target, self.read(target))
        for other in ("weight-0", "weight-1", "weight-3"):
            self.assert_payload(other, self.read(other, bank=intervention))
        with self.assertRaises(ValueError):
            MemoryBank(
                self.bank.K,
                changed,
                self.bank.metadata,
                self.bank.generation,
                self.bank.parent_digest,
                self.bank.digest,
            )

    def test_revocation_zeroes_actual_value_row(self):
        for index in range(4):
            self.write(f"row-{index}")
        index = next(
            i for i, row in enumerate(self.bank.metadata) if row.memory_id == "row-1"
        )
        before = self.bank
        self.bank, receipt = revoke(
            before,
            memory_id="row-1",
            expected_generation=before.generation,
            expected_digest=before.digest,
        )
        expected = before.V.copy()
        expected[index] = 0
        np.testing.assert_array_equal(self.bank.V, expected)
        self.assertEqual(self.read("row-1")["status"], "Revoked")
        for other in ("row-0", "row-2", "row-3"):
            self.assert_payload(other, self.read(other))

    def test_explicit_invalid_digest_cannot_request_new_identity(self):
        self.write("identity")
        for invalid in (None, 0):
            with self.subTest(digest=invalid), self.assertRaises(ValueError):
                MemoryBank(
                    self.bank.K,
                    self.bank.V,
                    self.bank.metadata,
                    self.bank.generation,
                    self.bank.parent_digest,
                    invalid,
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
