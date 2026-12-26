from copy import deepcopy
from types import SimpleNamespace
import unittest

from ..direct_flight.simulator import Request
from ..direct_flight.test_flight import leg
from .cache import Cache, HEAD, KEY, PRICE, pack, unpack


class Mock:
    def __init__(self):
        self.item = leg("X", "A", "B", "12:00:00", "14:00:00", seats=1)
        self.item.prices["business"] = 90
        self.item.available_seats["business"] = 0
        self.db = SimpleNamespace(flights=SimpleNamespace(scans=0))

    def search_direct_flight(self, u, v, day):
        self.db.flights.scans += 1
        row = deepcopy(self.item)
        row.date = day
        return [row]


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.codes, self.old, self.new = ["A", "B"], "00"*32, "11"*32
        self.q = Request("A", "B", "2024-05-10", 0)
        self.tool = Mock()
        self.cache = Cache("shared", self.codes)
        self.cache.advance(self.old, self.q.date, 0)

    def get(self, role=0, cache=None, q=None):
        c, q = cache or self.cache, q or self.q
        return c.lookup(role, c.key(q, 0), q, 0, self.tool, {("A", "B"): 1}, {})

    def test_projection(self):
        first = self.get()
        self.assertEqual((first.price, first.facts), (100, {1: 9}))
        self.assertIsNone(self.get(1, q=Request("A", "B", self.q.date, 1)).price)
        self.assertEqual(self.tool.db.flights.scans, 1)
        self.assertEqual(self.cache.roles[1]["other"], 1)
        self.assertEqual(self.cache.stats["peak"], 166)
        self.assertEqual((KEY.size, HEAD.size, PRICE.size), (46, 10, 36))

    def test_silent_change_requires_version(self):
        self.get()
        self.tool.item.prices["economy"] = 777
        self.tool.item.available_seats["economy"] = 8
        self.assertEqual(self.get().price, 100)
        self.cache.advance(self.new, self.q.date, 1)
        refreshed = self.get()
        self.assertEqual((refreshed.price, refreshed.facts), (777, {1: 11}))
        self.assertEqual(self.cache.stats["dropped"], 1)

    def test_day_and_half(self):
        cache = Cache("half", self.codes)
        cache.advance(self.old, self.q.date, 0)
        self.get(cache=cache)
        self.assertFalse(cache.advance(self.old, self.q.date, 23))
        self.assertTrue(cache.advance(self.old, self.q.date, 24))
        self.get(cache=cache)
        self.assertTrue(cache.advance(self.old, "2024-05-11", 0))
        self.get(cache=cache, q=Request("A", "B", "2024-05-11", 0))
        self.assertEqual(cache.roles[0]["misses"], 3)

    def test_action_separation(self):
        bad_key = self.cache.key(self.q, 1)
        with self.assertRaises(ValueError):
            self.cache.lookup(0, bad_key, self.q, 0, self.tool, {}, {})
        self.assertEqual(self.tool.db.flights.scans, 0)

    def test_independent(self):
        for mode, count in (("none", 4), ("audit", 3), ("independent", 2), ("shared", 1)):
            cache = Cache(mode, self.codes)
            cache.advance(self.old, self.q.date, 0)
            for i in range(4):
                self.get(i % 2, cache)
            self.assertEqual(sum(x["misses"] for x in cache.roles), count)

    def test_missing(self):
        packed = pack(1, 0, 1, [(None, self.old)]*3, {1: 8})
        for profile in range(3):
            role, value = unpack(packed, profile)
            self.assertEqual((role, value.price, value.facts), (1, None, {1: 8}))
        with self.assertRaises(ValueError):
            unpack(packed[:-1], 0)
