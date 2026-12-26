"""Local update controls on artificial projections."""
from dataclasses import replace
import json
from time import perf_counter_ns
from types import SimpleNamespace
import unittest

import numpy as np

import hybrid as h
from ..hidden_packed import codec as q
from . import audit, owner, study


class OwnerTest(unittest.TestCase):
    def setUp(self):
        cfg = q.Config(96, 12, 2., .1)
        view = q.Map.restore(cfg, q.center_packet(np.eye(96)))
        self.geo = SimpleNamespace(identity="fixture", mapping=view, ridge=10.)
        self.x = h.augment(np.random.default_rng(111).normal(size=(36, 96)))
        self.x[0, :-1] = 0.
        self.manifest = {(0, 0): tuple(range(18)), (0, 1): tuple(range(18, 36))}
        self.target = {(0, 0): tuple(range(1, 18)), (0, 1): tuple(range(18, 36))}
        self.inputs = {0: self.x}

    def test_projection_bytes(self):
        for bits in owner.MODES:
            rows = owner.encode(self.x, bits)
            self.assertEqual(len(rows[0]), owner.row_bytes(bits))
            decoded = owner.decode(rows, bits)
            np.testing.assert_array_equal(decoded, audit.requantize(self.x, bits))
            if bits != 64:
                maximum = np.abs(self.x[:, :-1]).max(axis=1)
                epsilon = 2**-24+(1+2**-24)/(2*(2**(bits-1)-1))
                self.assertTrue((np.abs(decoded-self.x).max(axis=1) <= epsilon*maximum).all())
            with self.assertRaises(ValueError):
                owner.decode([rows[0][:-1]], bits)

    def test_erase_replays_without_plaintext(self):
        for rate in owner.MODES:
            active = owner.Session(self.geo, rate, {0: 0})
            active.bootstrap(self.manifest, self.inputs)
            event = owner.Request(1, "fixture", rate, (0, 0), 0)
            b, check, stats = active.remove(0, event)
            other = owner.Session(self.geo, rate, {0: 0})
            target, expected, _ = other.bootstrap(self.target, self.inputs)
            self.assertEqual(check, expected)
            np.testing.assert_array_equal(b, target)
            self.assertEqual(stats["touched"], 17)
            self.assertNotIn(0, active.stores[0][0])
            with self.assertRaises(PermissionError):
                active.remove(0, event)
            with self.assertRaises(PermissionError):
                active.remove(0, replace(event, version=2))

    def test_request_binding(self):
        active = owner.Session(self.geo, 12, {0: 0})
        active.bootstrap(self.manifest, self.inputs)
        event = owner.Request(1, "fixture", 12, (0, 0), 0)
        previous = active.state.checksum()
        for actor, request in ((1, event), (8, event), (0, replace(event, bits=16)),
                               (0, replace(event, basis_id="wrong")), (0, replace(event, row=88)),
                               (4, replace(event, key=(0, 4)))):
            with self.assertRaises(PermissionError):
                active.remove(actor, request)
            self.assertEqual(active.state.checksum(), previous)
        del active.stores[0][0][2]
        with self.assertRaises(PermissionError):
            active.remove(0, event)
        with self.assertRaises(PermissionError):
            active.snapshot(perf_counter_ns(), 0, 0, 0, 0.)

    def test_ambiguous_without_local_history(self):
        self.assertTrue(study.ambiguity(self.geo)["distinct_choices"])

    def test_discard_group_is_over_removal(self):
        active = owner.Session(self.geo, 64, {0: 0}, discard_group=True)
        active.bootstrap(self.manifest, self.inputs)
        self.assertFalse(active.stores)
        _, _, stats = active.remove(0, owner.Request(1, "fixture", 64, (0, 0), 0))
        self.assertEqual(stats["extra"], 17)
        self.assertNotIn((0, 0), active.state.packets)

    def test_evidence(self):
        root = study.HERE
        if not (root/"results.json").exists():
            self.skipTest("requires study")
        data = json.loads((root/"results.json").read_bytes())
        self.assertEqual(data["matches"], 40)
        for key, digest in data["sources"].items():
            self.assertEqual(study.c.digest((root/key).read_bytes()), digest)
        for trial in data["trials"].values():
            self.assertEqual(set(trial), set(study.ARMS))
            for arm, logs in trial.items():
                self.assertEqual(len(logs), 9)
                for step, row in enumerate(logs):
                    if arm == "drop":
                        self.assertEqual(row["projection_bytes"], 0)
                        continue
                    self.assertTrue(row["audit"]["verified"])
                    self.assertEqual(row["projection_bytes"],
                                     (4393-step)*owner.row_bytes(study.PRECISION[arm]))
                    if arm == "fp64":
                        self.assertTrue(all(v["changes"] == 0 for v in row["panels"].values()))
