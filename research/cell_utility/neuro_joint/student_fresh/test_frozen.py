import json
import unittest
from fractions import Fraction as F
from random import Random

import numpy as np

from . import freeze, generator as g, live, study as st


class Frozen(unittest.TestCase):
    def test_seed(self):
        self.assertEqual(live.parse(b"c"*64 + b"\n"), "c"*64)
        for raw in (b"c"*64, b"C"*64+b"\n", b"0"*64+b"\n", b"7"*65+b"\n", b"123\n"):
            with self.assertRaises(ArithmeticError):
                live.parse(raw)

    def test_templates(self):
        rng = Random(0)
        for i in range(4):
            for _ in range(80):
                cue, goal, text = g.wording(rng, i)
                self.assertEqual((i == 3), (cue == -1))
                self.assertEqual(sum(g.feat.cues(text)), int(i < 3))
                self.assertIn(goal, g.GOALS)

    def test_unseen_cue_uniform(self):
        plans = {(0, cue): {st.MAIN: {st.s.Node(3 + cue): F(1)}} for cue in range(4)}
        averaged = st.choose(plans, 0, -1, st.MAIN, 5)
        self.assertEqual(averaged, {st.s.Node(j): F(1, 4) for j in range(3, 7)})
        self.assertEqual(st.choose(plans, 0, 1, st.MAIN, 7), {st.s.Node(4): F(1)})

    def test_failures_retained(self):
        records = [(None, -1, -1, -1, "wrong_action"), (None, -1, -1, 5, "wrong_proposal")]
        counts, info = st.run_policy({}, records, st.MAIN, 100)
        self.assertEqual(info["failed_prefixes"], 2)
        self.assertEqual(info["worst_seen"], "1")
        self.assertEqual(st.metrics(counts, 100)["exact"], "-11/20")

    def test_stratified(self):
        rows = np.zeros((16, len(st.FIELDS)), dtype=np.int64)
        rows[:, 1] = 100
        main = rows.copy()
        main[:4, 0] = 100
        stats = st.analysis({st.MAIN: main, "safe3": rows}, 100, 4)
        self.assertEqual(stats["overall"]["safe3"]["paired"]["ci"], [.25, .25])
        self.assertEqual(stats[g.GROUPS[0]][st.MAIN]["exact"], "1")
        self.assertEqual(stats[g.GROUPS[1]][st.MAIN]["exact"], "0")

    def test_immutable(self):
        lock = json.loads((freeze.HERE/"lock.json").read_bytes())
        for key, value in freeze.assumptions().items():
            self.assertEqual(lock[key], value)
        self.assertEqual(lock["development"]["n"], 32)
        self.assertTrue(lock["development"]["pristine"])
        self.assertEqual(lock["exposure"][st.MAIN]["cases"], 80)
        self.assertLessEqual(F(lock["exposure"][st.MAIN]["worst"]), st.s.LIMIT)
