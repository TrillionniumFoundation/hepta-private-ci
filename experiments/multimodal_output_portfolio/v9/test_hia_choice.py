"""Arithmetic, legal-action, tie, and full-depth checks without a compiler."""

from fractions import Fraction
from pathlib import Path
import math
import random
import sys
import unittest

from check_hia_choice import exact, sessions
from hia_choice import BOUND, RESERVES, decide, select, source, step
from hia_law import backup, enumerate_plans
from law_control import Model
from mp1 import Trace, digest


class ChoiceTests(unittest.TestCase):
    def test_assembly(self):
        self.assertEqual(source(), Path(__file__).with_name("pair_choice.hia").read_bytes())

    def test_profile_rejections(self):
        for j, bad in ((0, -1), (0, 1), (1, 0), (2, 16), (3, -BOUND-1),
                       (4, 1), (8, BOUND+1), (11, -(1 << 63))):
            row = [0, RESERVES[0], 0, 0] + [0]*8
            row[j] = bad
            self.assertEqual(step(row), -1)
        self.assertEqual(step([2, RESERVES[2], 1, 0] + [0]*8), -1)
        with self.assertRaises(ValueError):
            decide(step, 0, RESERVES[0], float("inf"), [None]*4)
        with self.assertRaises(ValueError):
            decide(step, 2, RESERVES[2], 1., [(0, 1)]*4)

    def test_range_and_tie(self):
        top, tiny = sys.float_info.max, math.ulp(0.)
        for stop, pairs, expected in (
                (1., [(1., tiny), None, None, None], 1),
                (top, [(top, top / 2), None, (top, top), None], 3),
                (0., [(top, -top), None, (tiny, tiny), (tiny, 0.)], 3),
                (-tiny, [None, None, None, None], 0),
                (-top, [(-top, -top)]*4, 0),
                (0., [(0., 0.)]*4, 0),
                (0., [None, (1., 0.), (0., 1.), None], 2)):
            self.assertEqual(exact(stop, pairs), expected)
            self.assertEqual(decide(step, 0, RESERVES[0], stop, pairs)[0], expected)

    def test_transport_survives_mp1_tolerance(self):
        latents = [digest(bytes([i])) for i in range(4)]
        ordinary = Trace(1, 0, digest(b"profile"), latents)
        self.assertEqual(ordinary.choose([1., math.nextafter(1., 2.), 0., 0., 0.]), 0)
        t = Trace(2, 0, digest(b"profile"), latents)
        choice, used = select(step, t, 1., [(1., 2.**-52), None, None, None])
        self.assertEqual((choice, used), (1, True))
        t.refined([digest(b"next"), *latents[1:]])
        self.assertEqual(select(step, t, -2., [None]*4)[0], 0)
        t.emitted(latents)
        self.assertEqual(len(t.tsv().splitlines()), 5)

    def test_full_tree_near_ties(self):
        model = Model(budget=3)
        rng = random.Random(8713)
        plans = list(enumerate_plans(model))
        self.assertEqual(len(plans), 11)
        for _ in range(128):
            table = {s: rng.choice([0., 1., -1., math.ulp(0.), math.nextafter(1., 2.)])
                     for s in model.stop}
            scores = {p: sum(Fraction(table[x]) for x in states) for p, states in plans}
            expected = max(scores, key=scores.get)
            for collapse in (True, False):
                self.assertEqual(backup(model, table, step, collapse)[0], expected)

    def test_replay_identity(self):
        _, _, result = sessions(step)
        self.assertEqual(result["tsv_sha256"],
                         "8ff6b69209cac75c1b7f615a60dbb3959947ac1fdf46a486faddff1ec4a053f5")


if __name__ == "__main__":
    unittest.main()
