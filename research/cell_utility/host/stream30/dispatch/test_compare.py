"""Technical repetitions and strict double deadline."""
from collections import Counter
from unittest import TestCase

from .compare import METHODS, order, score


class Pairs(TestCase):
    def test_matched_rounds(self):
        rows = list(order(12))
        self.assertEqual(len(set(rows)), 144)
        for s in ("changed", "same"):
            names = [m for _, script, m in rows if s == script]
            for start in range(len(METHODS)):
                self.assertEqual(Counter(names[start::6]), {m: 2 for m in METHODS})

    def test_two_clocks(self):
        refs = [dict(positions=[(10, None, False)])]*5
        observed = [dict(positions=[p]) for p in [
            (13, 10, True), (9, 9, True), (15, 8, False), (11, None, False), (11, 9, True)]]
        out = score(observed, refs, [0])
        self.assertEqual(out["actual"], [2, 1])
        self.assertEqual(out["paired"], [2, 1])
        self.assertEqual(out["both"], [1, 1])
        self.assertEqual(out["only_self"], 1)
        self.assertEqual(out["both_ms"], 0)
        self.assertEqual(out["missing"], 1)
