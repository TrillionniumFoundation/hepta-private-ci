"""Local failures and aggregate evidence for the frozen stream."""
import json
import unittest

import numpy as np

import hybrid as h
from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import audit, calibrate as cal, kernel as k, protocol as q, study, worker


class TrainingTest(unittest.TestCase):
    def setUp(self):
        self.x = h.augment(np.random.default_rng(193).normal(size=(8, 96)))
        self.y = np.eye(10)[np.zeros(8, int)]

    def test_full_matrix_removal(self):
        mapped = k.Features("rff384", 101, .9)
        running = q.Running("rff384", .1, "task")
        a = mapped.transform(self.x)
        b = mapped.transform(np.vstack((self.x, self.x)))
        packet = w.binary(p.block(a, self.y))
        second = w.binary(p.block(b, np.roll(np.vstack((self.y, self.y)), 3, axis=1)))
        running.update({0: 8}, {0: packet}, ())
        first = running.solve()
        running.update({10: 16}, {10: second}, ())
        self.assertGreater(np.abs(first-running.solve()).max(), 1e-3)
        running.update({}, {}, (10,))
        expected = audit.batch(a, self.y, np.full(8, 336.9/8), .1)
        np.testing.assert_allclose(running.solve(), expected, atol=1e-10)
        with self.assertRaises(ValueError):
            running.update({}, {}, (10,))
        with self.assertRaises(ValueError):
            running.update({}, {}, (0,))
        with self.assertRaises(ValueError):
            running.update({0: 8}, {0: packet}, ())
        with self.assertRaises(ValueError):
            running.update({11: 9}, {11: packet}, ())
        np.testing.assert_allclose(running.solve(), expected, atol=1e-10)

    def test_worker_barriers(self):
        worker0 = worker.Client(0, 11, False)
        with self.assertRaises(PermissionError):
            worker0.moments("unit", b"")
        install = b"".join(p.ITEM.pack(i, 0, 8)+w.binary(self.x) for i in (0, 4, 8))
        worker0.install(0, install)
        with self.assertRaises(PermissionError):
            worker0.install(0, install)
        with self.assertRaises(PermissionError):
            worker0.install(1, b"")
        with self.assertRaises(PermissionError):
            worker0.moments("unit", q.SCALE.pack(2.)+bytes([10]))
        for name in k.ARMS:
            payload = q.SCALE.pack(2.)+bytes(q.prototype_bytes(name))+bytes([0, 4, 8])
            self.assertEqual(len(worker0.moments(name, payload)), q.numbers(name)*8*3)
            with self.assertRaises(PermissionError):
                worker0.moments(name, payload)
        self.assertFalse(worker0.batch)
        with self.assertRaises(ValueError):
            worker0.install(1, p.ITEM.pack(14, 0, 8)+w.binary(self.x))

    def test_prototypes(self):
        options = dict.fromkeys(k.ARMS, dict(sigma2=1., ridge=.1, rule="row"))
        dictionaries = {arm: np.zeros((k.basis(arm), k.D)) for arm in k.ARMS if "nys" in arm}
        packet = q.encode(options, dictionaries)
        for arm, (_, _, payload) in q.decode(packet).items():
            f = q.feature(arm, 11, payload)
            self.assertEqual(f.transform(self.x).shape, (8, k.width(arm)+1))
        for bad in (packet[:-1], packet+b"!"):
            with self.assertRaises(ValueError):
                q.decode(bad)

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("run full study to check evidence")
        report = json.loads(path.read_bytes())
        for key, digest in report["sources"].items():
            self.assertEqual(study.c.digest((study.HERE/key).read_bytes()), digest)
        self.assertEqual(report["sources"]["freeze.json"], study.LOCK)
        frozen = json.loads((study.HERE/"freeze.json").read_bytes())
        self.assertEqual(len(cal.options(frozen)), 7)
        for direction in ("forward", "reverse"):
            data = report[direction]
            self.assertEqual(len(data["trials"]), len(h.SEEDS))
            for arm in k.ARMS:
                summary = data["summary"][arm]
                self.assertTrue(summary["all_ok"])
                self.assertEqual(len(summary["steps"]), 6)
                self.assertEqual(summary["steps"][5]["bytes"], 0)
                self.assertEqual(summary["steps"][4]["cache"], 27*q.numbers(arm)*8)
                expected = 5*8*w.HEAD.size+4*(8+q.prototype_bytes(arm))+27*(1+8*q.numbers(arm))
                self.assertEqual(summary["bytes"], expected)
                for j, step in enumerate(summary["steps"]):
                    both = all(row[arm][j]["delta"]["fresh_bp"] >= -.03 for row in data["panels"].values())
                    self.assertEqual(step["both"], both)
                for trial in data["trials"].values():
                    self.assertEqual(sum(a["admitted"] for a in trial["stages"]), 6076)
                    self.assertTrue(all(a["stats"][arm]["verified"] for a in trial["stages"]))
