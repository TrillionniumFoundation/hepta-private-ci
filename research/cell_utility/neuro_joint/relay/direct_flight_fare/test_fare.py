from types import SimpleNamespace
import unittest

from ..direct_flight.simulator import Request
from ..direct_flight_purchase.buy import Event
from .history import INF, LEG, join, pack, unpack, pool, table_pack, table_unpack
from .decision import consider


class Fare(unittest.TestCase):
    def test_connection(self):
        a = (0, 1, 30, 60, 7, 20, 40)
        b = (1, 2, 2760, 3000, 7, 30, 70)
        r = {(0, 2): 0}
        legs = {a, b}
        self.assertEqual(join(legs, r)[:3], (50, 200, 110))
        self.assertEqual(join({a, (1, 2, 2759, 3000, 7, 30, 70)}, r)[:3], (INF,)*3)
        self.assertEqual(join({a, (1, 2, 2760, 3000, 1, 30, 70)}, r)[:3], (50, INF, INF))
        shards = [{a}, {b}]+[set() for _ in range(6)]
        tables, meta = pool(shards, r, False)
        self.assertEqual((tables, meta), pool(shards, r, True))
        self.assertEqual(tables[7], join(legs, r))
        self.assertTrue(all(join(s, r)[0] == INF for s in shards))
        self.assertEqual(meta["wire"], 19+7*1545)
        self.assertEqual(LEG.size, 19)

    def test_wire(self):
        one = (0, 19, 0, 86399, 7, 0, INF-1)
        self.assertEqual(unpack(pack({one})), {one})
        self.assertEqual(unpack(pack(set())), set())
        for bad in (b"", b"\0"*5, pack({one})[:-1]):
            self.assertRaises(ValueError, unpack, bad)
        self.assertRaises(ValueError, pack, {(0, 0, 0, 5, 1, 0, 0)})
        self.assertRaises(ValueError, pack, {(0, 1, 1, 1, 1, 0, 0)})
        self.assertRaises(ValueError, pack, {(0, 1, 0, 1, 1, 0, INF)})
        self.assertRaises(ValueError, table_unpack, b"")
        table = (0, INF-1)+(INF,)*382
        self.assertEqual(table_unpack(table_pack(table)), table)
        self.assertRaises(ValueError, table_unpack, table_pack(table)+b"\0")
        self.assertRaises(ValueError, join,
                          {(0, 1, 0, 1, 7, INF-1, 0), (1, 2, 2701, 2800, 7, 2, 0)}, {(0, 2): 0})

    def test_ties_wait_and_right(self):
        q = Request("a", "b", "day", 0)
        options = iter([10, 8])
        src = SimpleNamespace(roster={("a", "b"): 0}, selected=lambda a, b:
                              SimpleNamespace(price=next(options), scans=5, signature="x"))
        events = [Event(batch, 2, q, d, False) for batch, d in ((0, 9), (1, 10), (2, 11), (48, 14))]
        result, _, why = consider(src, events, "local", {"local": [(9,)]*8}, {1}, 0)
        self.assertEqual(why, ["not_lower", "buy", "exhausted", "buy"])
        self.assertEqual(result[:10], [2, 1, 10, 1, 2, 3, 4, 0, 0, 8000])
