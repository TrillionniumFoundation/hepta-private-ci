from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import edit as e, train


class Statistics(unittest.TestCase):
    def test_receipts(self):
        store = e.Store()
        data = e.count([(0, {"contact.mail": ["sample"]}, {"email": "sample"})])
        store.accept("one", data)
        self.assertEqual(store.total, data)
        with self.assertRaises(ArithmeticError):
            store.accept("one", data)
        self.assertEqual(store.total, data)
        store.accept("other", data)
        self.assertEqual(store.total, e.combine(data, data))
        store.remove("one")
        with self.assertRaises(ArithmeticError):
            store.remove("one")
        self.assertEqual(store.total, data)
        store.remove("other")
        self.assertEqual(store.total, e.ZERO)
        with self.assertRaises(ArithmeticError):
            store.accept("one", data)

    def test_invalid_counters(self):
        with self.assertRaises(ArithmeticError):
            e.validate((0,) * (e.SIZE-1) + (1,))
        with self.assertRaises(ArithmeticError):
            e.validate((-1,) + e.ZERO[1:])
        with self.assertRaises(ArithmeticError):
            e.combine((2**63-1,) + e.ZERO[1:], (1,) + e.ZERO[1:])

    def test_merging_different_views(self):
        t = e.count([(0, {"contact.mail": ["a"], "contact.given": ["a"]}, {"email": "a"})])
        ambiguous = e.combine(t, t)
        self.assertIsNone(e.select(ambiguous)[0]["email"])
        hint = e.count([(0, {"contact.mail": ["b"], "contact.given": ["a"]}, {"email": "b"})])
        merged = e.combine(ambiguous, hint)
        self.assertEqual(e.select(merged)[0]["email"], "contact.mail")
        self.assertEqual(e.combine(merged, hint, -1), ambiguous)

    def test_duplicate_marginals(self):
        for n in range(1, 7):
            shares = e.shapley(list(range(n)), lambda group: F(bool(group)))
            self.assertTrue(all(v == F(1, n) for v in shares.values()))
        gains = e.shapley(["A", "B"], lambda group: F(len(group) == 2))
        self.assertEqual(gains, {"A": F(1, 2), "B": F(1, 2)})

    def test_frozen(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(lock["width"], 244)
        self.assertEqual(len(lock["removals"]), 9)
        self.assertEqual(len(set(lock["plans"])), 4)
        self.assertEqual({x["choices"] for x in lock["aliases"]}, {lock["plans"][3]})
        for path, stamp in lock["sources"].items():
            self.assertEqual(sha256((train.HERE/path).read_bytes()).hexdigest(), stamp)
