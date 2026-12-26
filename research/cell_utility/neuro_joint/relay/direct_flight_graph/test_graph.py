import unittest

from ..direct_flight.simulator import Request
from ..direct_flight.test_flight import leg
from .graph import Edge, N, index, minima, project, support, transfer
from .wire import ACK, BIT_BYTES, HEADER, RECORD, accept, bitmap, distribute, frame, receive, unpack, upload


class Graph(unittest.TestCase):
    def setUp(self):
        self.a = Edge(0, 1, 0, 20, 50, 100, 300, 7)
        self.b = Edge(1, 2, 0, 2750, 3300, 120, 320, 5)
        self.c = Edge(0, 2, 0, 30, 2900, 250, 620, 7)
        self.plan = bytes(32)

    def test_projection(self):
        self.assertTrue(self.a.valid())
        self.assertFalse(Edge(0, 0, 0, 20, 50, 5, 8, 1).valid())
        self.assertFalse(Edge(0, 1, 0, 20, 50, 5, 8, 2).valid())
        sample = leg("A", "X", "Y", "08:00:00", "09:00:00")
        sample.available_seats["business"] = 0
        sample.prices["business"] = 99
        data = project(sample, sample.date, ["X", "Y"], [sample.date])
        self.assertEqual(data.mask, 3)
        self.assertIsNone(project(sample, sample.date, ["X", "Y"], []))

    def test_minima(self):
        ds = {self.a, self.b, self.c}
        d, t = result = minima(ds)
        first, four, business = [index(0, 2, 0, p) for p in range(3)]
        self.assertEqual(set(d), support(ds))
        self.assertEqual(t, {first: 220, business: 620})
        self.assertEqual(transfer(first, result, 0), 1)
        self.assertEqual(transfer(business, result, 1), 0)
        self.assertEqual(transfer(four, result, 1), 0)
        self.assertEqual(transfer(index(1, 4, 0, 0), result, 1), 1)
        too_soon = Edge(1, 2, 0, 2749, 3000, 1, 1, 7)
        self.assertFalse(minima({self.a, too_soon})[1])

    def test_wire(self):
        self.assertEqual((HEADER.size, ACK.size, RECORD.size, BIT_BYTES), (47, 39, 20, 428))
        for data in ({self.a, self.b}, set()):
            msg = frame(1, 2, 0, self.plan, data)
            out, ack = receive(msg, 1, 2, 0, self.plan)
            accept(msg, ack, 1, 2, 0)
            self.assertEqual(out, data)
            with self.assertRaises(ValueError):
                receive(msg+b"x", 1, 2, 0, self.plan)
            with self.assertRaises(ValueError):
                receive(msg, 1, 2, 0, b"x"*32)
            with self.assertRaises(ValueError):
                accept(msg, ack[:-1], 1, 2, 0)

    def test_bitmap(self):
        self.assertEqual({index(u, v, day, p) for u in range(20) for v in range(20)
                          if u != v for day in range(3) for p in range(3)}, set(range(N)))
        values = {0, 1, 8, N-1}
        raw = bitmap(values)
        self.assertEqual(unpack(raw), values)
        with self.assertRaises(ValueError):
            unpack(raw[:-1]+bytes([16]))
        with self.assertRaises(ValueError):
            bitmap({N})

    def test_aggregate(self):
        shards = [{"A": {self.a} if i % 2 else {self.b}} for i in range(8)]
        graph, ledger = upload(shards, "A", self.plan, {})
        self.assertEqual(graph, {self.a, self.b})
        self.assertEqual(ledger["total"], 7*(20+86))
        bits, stats = upload(shards, "support", self.plan, {})
        self.assertEqual(bits, support(graph))
        rx, costs = distribute(bits, 2, self.plan, {})
        self.assertEqual(stats["total"]+costs["total"], 14*(428+86))
        self.assertTrue(all(unpack(v) == bits for v in rx))
