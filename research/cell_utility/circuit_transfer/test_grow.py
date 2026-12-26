from fractions import Fraction as Q
from itertools import combinations, product
import unittest

import numpy as np

from grow import Panel, Trial, allocate, combine, neighbors, reassign, select, split, union
from teachers import NAMES, Study, metric, mean, prefix, summarize


def fixture():
    groups = {str(i): i//2 for i in range(30)}
    blocks = tuple([str(j) for j in span] for span in (range(22), range(22, 27), range(27, 30)))
    bank = {}
    for i, teacher in enumerate(NAMES):
        bank[teacher] = {k: [prefix.Step(k, f"{i}/{k}/{t}", teacher, True,
                                        (int(k)%2, t%2)+(0,)*62, (t+int(k)+i)%3, False)
                             for t in range(int(k)%4+2)] for k in groups}
    return Study("airline", blocks, groups, bank, {})


class TestGrow(unittest.TestCase):
    def test_balanced_partition(self):
        st = fixture()
        parts = allocate(st, "mini")
        full = summarize(st.collect("mini", 0), st.actions)
        seen = set()
        for item in parts:
            ids = {st.cluster[s.split("/")[1]] for s in item.samples}
            self.assertFalse(seen & ids)
            seen.update(ids)
        for size in (1, 2, 4, 8):
            a = combine(split(parts, size, "fixed"))
            self.assertEqual(full.samples, a.samples)
            np.testing.assert_array_equal(full.g, a.g)
            np.testing.assert_array_equal(full.h, a.h)
            self.assertTrue(combine(split(parts, size, "more")).samples <= full.samples)
        with self.assertRaises(ValueError):
            combine([parts[0], parts[0]])
        with self.assertRaises(ValueError):
            split(parts, 3, "fixed")

    def test_contacts(self):
        for n, seed in product(range(1, 25), range(4)):
            group = tuple((i,) for i in range(n))
            pairs = neighbors(group, seed, 1)
            self.assertEqual(pairs, neighbors(group[::-1], seed, 1))
            self.assertEqual(len(pairs), n*min(n-1, 4)//2)
            self.assertTrue(all(sum(a in pair for pair in pairs) == min(n-1, 4) for a in group))

    def test_proposal_choices(self):
        edges = list(combinations([(j,) for j in range(4)], 2))
        for values in product(range(3), repeat=6):
            rows = [(a, b, v) for (a, b), v in zip(edges, values) if v]
            picks = select(rows[::-1])
            self.assertEqual(bool(picks), bool(rows))
            self.assertEqual(len({i for pair in picks for i in pair}), 2*len(picks))
            if rows:
                self.assertIn(min(rows, key=lambda v: (-v[2], v[:2]))[:2], picks)

    def test_unanimity_blocks_profitable_loss(self):
        t = Trial.__new__(Trial)
        t.origin = ("x", "y")
        for x, y, passed in ((1, 2, True), (1, 1, False), (0, 9, False), (2, 0, False)):
            t.rate = lambda group, name: 1 if len(group) == 1 else dict(x=x, y=y)[name]
            self.assertEqual(t.benefit((0,), (1,)), Q(x+y-2) if passed else None)
        with self.assertRaises(ValueError):
            union((1,), (1, 2))

    def test_organized_student(self):
        data = fixture()
        bank = NAMES[:3]
        shares = tuple(p for k in bank for p in allocate(data, k))
        panels = {k: Panel(data, k, 1) for k in bank}
        t = Trial(tuple(k for k in bank for _ in range(8)), shares, panels)
        first, lock = t.grow(3)
        self.assertEqual(t.grow(3)[1], lock)
        self.assertEqual(24-len(lock["parts"]), len(lock["history"]))
        self.assertGreaterEqual(lock["gain"], 0)
        self.assertEqual(lock["gain"]+lock["start"], lock["end"])
        for j in range(12):
            control = reassign(lock["parts"], 3, j)
            self.assertEqual(sorted(map(len, lock["parts"])), sorted(map(len, control)))
        score = Panel(data, NAMES[-1], 2)
        for head in first["random"]+first["selected"]:
            observed = score.score(head, True)
            self.assertEqual(observed["full"], mean(metric(data, score.rows, score.predict(head))))
        with self.assertRaises(ValueError):
            t.student(((1,), (1,)))
