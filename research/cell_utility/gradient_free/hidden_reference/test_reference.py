"""No production access. An immutable synthetic manifest exercises release failures."""
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

import numpy as np

from .. import clinc as c
from ..hidden_packed import codec as q
from ..hidden_shares import shares as s
from . import basis, ledger, study


class ReferenceTest(unittest.TestCase):
    def setUp(self):
        sizes = {t: 120 if t < 10 else 96 for t in range(27)}
        self.plan = list(basis.phases(sizes, 11))
        self.cfg = q.Config(0, 12, 2., 10.)
        self.geo = SimpleNamespace(identity="public", mapping=SimpleNamespace(cfg=self.cfg), ridge=10.,
            manifest_key=c.digest(c.canonical(basis.reference(self.plan[0], True))))

    def test_immutable_pool(self):
        for m in self.plan:
            self.assertEqual(basis.reference(m, True), basis.reference(self.plan[0], True))
        self.assertNotEqual(basis.reference(self.plan[0], False), basis.reference(self.plan[1], False))
        self.assertEqual([len(v) for v in self.plan], [118, 118, 91, 64])
        self.assertEqual(self.plan[0][0, 0][1:], self.plan[1][0, 0])
        self.assertFalse(any(user in (0, 2) for task, user in self.plan[-1]))

    def test_version_and_shape(self):
        version = ledger.Gate()
        old = ledger.Snapshot(version.revoke(), self.geo.identity, bytes(97*10*8))
        version.publish(1, self.geo, old)
        self.assertEqual(version.require(old, self.geo).shape, (97, 10))
        other = SimpleNamespace(identity="different", mapping=self.geo.mapping)
        with self.assertRaises(PermissionError):
            version.require(old, other)
        corrupt = ledger.Snapshot(old.version, old.identity, bytes(97*10*8-1)+b"z")
        with self.assertRaises(PermissionError):
            version.require(corrupt, self.geo)
        version.revoke()
        with self.assertRaises(PermissionError):
            version.require(old, self.geo)
        with self.assertRaises(PermissionError):
            version.publish(2, self.geo, old)
        self.assertEqual(old.model(self.geo).shape, (97, 10))

    def test_old_projection_cannot_supply_new_statistics(self):
        x = np.array([[1., 0.], [1., 1.]])
        old = x @ np.array([1., 0.])
        new = x @ np.array([0., 1.])
        self.assertEqual(old[0]**2, old[1]**2)
        self.assertNotEqual(new[0]**2, new[1]**2)

    def test_no_contribution_record(self):
        model = ledger.Ledger(self.geo, True)
        with self.assertRaises(PermissionError):
            model.update(None, self.plan[0], self.plan[1], 2)

    def test_missing_rows_never_reactivate_a_version(self):
        gate = ledger.Gate()
        gate.revoke()
        model = ledger.Ledger(self.geo, True)
        full = self.plan[0]
        target = self.plan[1]
        def encode(data, feature, t, ids):
            z = np.ones((len(ids), 97))
            return s.compact(q.encode(z, t % 10, self.cfg), self.cfg, len(ids))
        with patch.object(ledger, "issue", encode):
            previous, before, _ = model.update(None, {}, full, 1)
            gate.publish(1, self.geo, previous)
        gate.revoke()
        with patch.object(ledger, "issue", side_effect=FileNotFoundError()):
            with self.assertRaises(FileNotFoundError):
                model.update(None, full, target, 2)
        self.assertEqual(before, model.checksum())
        with self.assertRaises(PermissionError):
            gate.require(previous, self.geo)
        with patch.object(ledger, "issue", encode):
            current, after, stats = model.update(None, full, target, 2)
        self.assertEqual(stats["packets_added"], 1)
        self.assertNotEqual(before, after)
        gate.publish(2, self.geo, current)
        with patch.object(ledger, "issue", side_effect=FileNotFoundError()):
            _, _, result = model.update(None, target, self.plan[2], 3)
        self.assertEqual(result["read_rows"], 0)
        self.assertEqual(result["packets_removed"], 27)

    def test_tainted_basis(self):
        geo = SimpleNamespace(mapping=self.geo.mapping,
            manifest_key=c.digest(c.canonical(basis.reference(self.plan[0], False))))
        with self.assertRaisesRegex(PermissionError, "basis invalidated"):
            ledger.Ledger(geo, False).update(None, self.plan[0], self.plan[1], 2)

    def test_result(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("run the reference study first")
        data = json.loads(path.read_bytes())
        for f, digest in data["sources"].items():
            self.assertEqual(c.digest((study.HERE/f).read_bytes()), digest)
        self.assertEqual(data["offline_copied_model_answers"], 1398)
        self.assertEqual(len(data["trials"]), 5)
        for trial in data["trials"].values():
            self.assertTrue(trial[-1]["joint"]["equal"])
            self.assertEqual(trial[-1]["joint"]["read"], 0)
            for j, phase in enumerate(trial):
                for arm in ("adaptive", "public"):
                    self.assertTrue(phase[arm]["valid_basis"])
                    self.assertTrue(phase[arm]["refit"]["verified"])
                    self.assertTrue(all(phase[arm]["gate"].values()))
                self.assertEqual(phase["stale"]["valid_basis"], j == 0)
                if j >= 2:
                    self.assertEqual(phase["public"]["read_rows"], 0)
        for meta in data["calibration"].values():
            candidates = meta["candidates"]
            self.assertEqual(len(candidates), 18)
            self.assertEqual(meta["winner"], max(range(18), key=lambda i: candidates[i]["macro"]))
