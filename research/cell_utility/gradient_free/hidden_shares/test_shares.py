"""Assignment, packet, reweighting, and deletion tests on synthetic inputs."""
from fractions import Fraction
import json
import unittest

import numpy as np

import hybrid as h
from ..hidden_packed import codec as q
from . import audit, shares as s, study


class ShareTest(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(32)
        self.cfg = q.Config(144, 12, 2., .1)
        centers = q.k.unit(self.rng.normal(size=(144, 96)))
        self.feature = q.Map.restore(self.cfg, q.center_packet(centers))

    def make(self, n):
        x = h.augment(self.rng.normal(size=(n, 96)))
        raw = q.encode(self.feature.transform(x), 2, self.cfg)
        packed = s.compact(raw, self.cfg, n)
        return x, raw, packed

    def test_ownership(self):
        for skew in (False, True):
            for n in (32, 33, 60, 336, 953):
                assignment = s.assignment(11, 10, n, skew)
                ids = np.concatenate(list(assignment.values()))
                np.testing.assert_array_equal(np.sort(ids), np.arange(n))
                self.assertGreaterEqual(min(map(len, assignment.values())), 8)
                self.assertEqual(len(assignment), 4)
        with self.assertRaises(ValueError):
            s.assignment(11, 10, 31, False)
        for reverse in (False, True):
            plan = list(s.schedule(reverse))
            self.assertEqual([len(live) for live, _, _ in plan[4:]], [78, 77, 61, 44, 42])
            self.assertFalse(any(t == 10 for t, m in plan[-1][0]))

    def test_rational_rounding(self):
        for n in (1, 2, 8, 29, 128, 6076):
            vals = np.array([-2*n*2**32, -15*n, -5*n, -1, 0, 1, 5*n, 15*n, 2*n*2**32], np.int64)
            target = np.array([round(Fraction(int(v)*3369, 10*n)) for v in vals])
            np.testing.assert_array_equal(s.weighted(vals, n), target)
            np.testing.assert_array_equal(audit.weight(vals, n), target)
            with self.assertRaises(ValueError):
                s.weighted(np.array([-2*n*2**32-1]), n)

    def test_tail_is_lossless(self):
        for n in (8, 9, 10, 60, 240, 241, 242):
            x, full, short = self.make(n)
            self.assertEqual(len(short), s.length(self.cfg, n))
            self.assertEqual(s.expand(short, self.cfg, n), full)
            g = s.contribution(short, self.cfg, n)
            np.testing.assert_array_equal(g, audit.refit(self.feature, x, 2))
            with self.assertRaises(ValueError):
                s.contribution(short[:-1], self.cfg, n)
            if n < self.cfg.d:
                self.assertLess(len(short), len(full))
                bad = full[:-2]+bytes([0, 0])
                with self.assertRaises(ArithmeticError):
                    s.compact(bad, self.cfg, n)

    def test_a_constant_direction_is_not_partition_invariant(self):
        def mass(n):
            x = h.augment(np.zeros((n, self.cfg.d-1)))
            x[:, 0] = 1.
            full = q.encode(x, 2, self.cfg)
            return int(s.contribution(s.compact(full, self.cfg, n), self.cfg, n)[-1])
        self.assertEqual(mass(16), 16*2**32)
        self.assertEqual(2*mass(8)-mass(16), -2352)

    def test_retraction_matches_fresh_split(self):
        state = s.State(self.cfg)
        fresh = s.State(self.cfg)
        batches = []
        for i, n in enumerate((8, 13, 28, 61)):
            x, _, packet = self.make(n)
            state.update((10, i), (packet, n))
            if i != 0:
                fresh.update((10, i), (packet, n))
                batches.append(x)
        with self.assertRaises(PermissionError):
            state.update((10, 3), (packet, 61))
        state.update((10, 0))
        self.assertEqual(fresh.checksum(), state.checksum())
        np.testing.assert_array_equal(fresh.solve(), state.solve())
        pooled = audit.refit(self.feature, np.vstack(batches), 2)
        self.assertFalse(np.array_equal(fresh.tasks[10][0], pooled))
        with self.assertRaises(PermissionError):
            state.update((10, 0))
        for i in (2, 3, 1):
            state.update((10, i))
        self.assertFalse(state.tasks)
        self.assertFalse(state.cache)
        self.assertFalse(state.upper.any())
        self.assertFalse(state.right.any())

    def test_domain_and_reference_boundary(self):
        state = s.State(self.cfg)
        _, _, packet = self.make(14)
        state.update((0, 4), (packet, 14))
        with self.assertRaises(PermissionError):
            state.update((0, 4))
        state.update((10, 1), (packet, 14))
        before = state.checksum()
        with self.assertRaises(ValueError):
            state.update((10, 2), (bytes([4])+packet[1:], 14))
        self.assertEqual(before, state.checksum())

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("requires live runs")
        data = json.loads(path.read_bytes())
        for source, digest in data["sources"].items():
            self.assertEqual(study.c.digest((study.HERE/source).read_bytes()), digest)
        for kind in ("balanced", "skewed"):
            self.assertEqual(data[kind]["common_state_changes"], 0)
            for order in ("forward", "reverse"):
                result = data[kind][order]
                self.assertEqual(len(result["gate"]["shares"]), 5)
                self.assertTrue(result["summary"]["verified"])
                for trial in result["trials"].values():
                    self.assertEqual(trial["padded_bytes"], 3732635)
                    self.assertEqual(trial["with_install"]-trial["bytes"], 6076*97*8)
                    self.assertEqual(len(trial["steps"]), 9)
                    for row in trial["steps"]:
                        self.assertTrue(row["integer"] and row["verified"])
                    for row in trial["steps"][5:]:
                        self.assertEqual(row["up"]+row["down"]+row["calls"]+row["raw"], 0)
