from types import SimpleNamespace as Object
import unittest
from .buy import Event, FIELDS, buy, choose, replay


class Mock:
    def __init__(self):
        self.calls = 0

    def selected(self, q, action):
        if action != 0:
            raise ValueError("unexpected arm")
        self.calls += 1
        return Object(price=q.direct, scans=1)


class Purchase(unittest.TestCase):
    def setUp(self):
        self.events = [Event(i, cell, Object(profile=0, direct=price), 80, delayed)
                       for i, cell, price, delayed in ((0, 0, 80, True), (1, 0, 40, False),
                                                      (1, 1, 40, False), (48, 0, None, False))]

    def test_cap(self):
        src = Mock()
        record, paid = buy(src, self.events, 10, "uniform")
        info = dict(zip(FIELDS, record, strict=True))
        self.assertEqual(paid, [False, None, True, False])
        self.assertEqual(src.calls, 3)
        self.assertEqual(info["extra_rounds"], 2)
        self.assertEqual(info["net_cents"], 70)
        self.assertEqual(info["no_history"], 6)
        self.assertRaises(ValueError, replay, "uniform", 10, self.events, [False, True, True, False])
        uncapped, _ = buy(src, self.events, 10, "all")
        self.assertEqual(uncapped[:2], [4, 2])

    def test_cold(self):
        src = Mock()
        cold, _ = buy(src, self.events, 10, "cold")
        self.assertEqual(cold[0], 0)
        self.assertEqual(src.calls, 0)
        self.assertTrue(choose("cold", 5, 0, 0))
        self.assertFalse(choose("optimistic", 20, 0, 0))
        self.assertFalse(choose("uniform", 10, 0, 8))
        self.assertTrue(choose("uniform", 10, 1, 8))

    def test_stop(self):
        misses = [Event(48*i, 0, Object(profile=i%2, direct=None), 80, False) for i in range(12)]
        src = Mock()
        capped, _ = buy(src, misses, 10, "uniform")
        self.assertEqual(capped[:2], [8, 0])
        by_profile, _ = buy(src, misses, 10, "profile")
        self.assertEqual(by_profile[:2], [12, 0])
