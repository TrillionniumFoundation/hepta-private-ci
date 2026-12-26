from types import SimpleNamespace
import unittest
from ..direct_flight.simulator import Request
from ..direct_flight_purchase.buy import Event
from .view import INF, minimum, send, receive, synchronize
from .experiment import buy_witness, classify


A = (0, 1, 70, 100, 7, 10, 25)
B = (1, 2, 2800, 2900, 1, 30, 45)


class Views(unittest.TestCase):
    def test_leg_boundaries(self):
        self.assertEqual(minimum({A, B}, 0, 2, 0), 40)
        self.assertEqual(minimum({A, B}, 0, 2, 1), INF)
        self.assertEqual(minimum({A, B}, 0, 2, 2), INF)
        self.assertEqual(minimum({A, (1, 2, 2799, 2900, 7, 30, 45)}, 0, 2, 0), INF)
        self.assertEqual(minimum({A, (1, 2, 2800, 2900, 7, 30, 45)}, 0, 2, 1), 160)
        self.assertEqual(minimum({A, (1, 2, 2800, 2900, 7, 30, 45)}, 0, 2, 2), 70)

    def test_wire(self):
        self.assertEqual(send(set()), b"\0\0")
        self.assertEqual(receive(send({A, B})), {A, B})
        self.assertRaises(ValueError, receive, send({A})[1:])
        self.assertRaises(ValueError, receive, send({B})+b"\0")
        self.assertRaises(ValueError, receive, b"\0\2"+send({A})[2:]*2)
        local = [set(), {A}, {B}, {A}]+[set() for _ in range(4)]
        for direction in (0, 1):
            union, up, down = synchronize(local, set(), direction)
            self.assertEqual((union, up, down), ({A, B}, 14+3*19, 14+11*19))
            self.assertEqual(synchronize(local, union, direction), (union, 14, 14))

    def test_causal_partition_and_cap(self):
        events = [Event(i, 0, Request("a", str(i), "day", 0), 90, False) for i in range(6)]
        prices = {e.q: tuple(50 if j >= i else INF for j in range(3))
                  for i, e in enumerate(events)}
        last = {e.q: 42 if i < 4 else INF for i, e in enumerate(events)}
        src = SimpleNamespace(truth={e.q: [int(i == 5), int(i != 5)] for i, e in enumerate(events)},
                              selected=lambda q, a: SimpleNamespace(price=40, scans=3, signature="good"))
        self.assertEqual(classify(src, events, prices, last, 5), [1, 1, 1, 1, 1])
        self.assertEqual(buy_witness(src, events, prices, 2, {0}, 10, True)[:6],
                         [3, 1, 3, 0, 10, 8990])
        self.assertRaises(ValueError, buy_witness, src, events, {k: (1,) for k in prices}, 0, set(), 0, False)
