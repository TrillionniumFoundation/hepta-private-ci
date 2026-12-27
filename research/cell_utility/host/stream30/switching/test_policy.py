"""Synthetic witness and prefix tests. No consumer, SDK or credentials."""
from itertools import product
from unittest import TestCase
from .policy import Gate, forecast
from ..shift.rule import Rule


class Policies(TestCase):
    def test_scope(self):
        with self.assertRaises(ValueError):
            Gate("Q")
        with self.assertRaises(ValueError):
            forecast("G", 0, [])

    def test_reset(self):
        for mode in "KAP":
            g = Gate(mode)
            for i in range(6):
                self.assertIsNone(g.read(i, ()))
                g.confirmed(i, i, ())
            for i in range(2):
                g.confirmed(i, i+1, ())
            self.assertEqual(g.read(5, ()), 0)
            g.clear()
            self.assertEqual(vars(g), vars(Gate(mode)))
            self.assertIsNone(g.read(5, ()))

    def test_distinct(self):
        g = Gate("A")
        for i in range(4):
            g.confirmed(i, 0, ())
        g.confirmed(1, 4, ())
        g.confirmed(1, 4, ())
        self.assertEqual(g.read(2, ()), 0)
        g.confirmed(3, 4, ())
        self.assertEqual(g.read(2, ()), 4)

    def test_interruption(self):
        history = [(i, i) for i in range(6)]+[(0, 3), (1, 5), (2, 0)]
        self.assertEqual([forecast(m, 4, history) for m in "KAP"], [4, 2, None])

    def test_same_prefix(self):
        prefix = [(i, 1) for i in range(6)]+[(1, 4)]
        answers = [forecast(m, 2, prefix) for m in "RQKAP"]
        self.assertEqual(answers, [1, 4, 4, 1, 4])
        self.assertEqual([answers.count(y) for y in (1, 4, 0)], [2, 3, 0])

    def test_all_short_prefixes(self):
        for deltas in product(range(6), repeat=4):
            for mode in "RQKAP":
                history = []
                rule = Rule(mode) if mode in "RQ" else Gate(mode)
                stream = [(i, (i+3) % 6) for i in range(6)]
                for i, d in zip((2, 1, 3, 2), deltas, strict=True):
                    stream.append((i, (i+3+d) % 6))
                for entry, method in stream:
                    self.assertEqual(rule.read(entry, ()), forecast(mode, entry, history))
                    rule.confirmed(entry, method, ())
                    history.append((entry, method))
                self.assertEqual(rule.read(5, ()), forecast(mode, 5, history))
