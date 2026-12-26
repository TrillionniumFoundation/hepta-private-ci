from itertools import permutations
import unittest

from ..direct_flight_fare.history import join, INF
from .price import Cell, publish, encode, decode

FIRST = (0, 1, 120, 150, 7, 25, 30)
LAST = (1, 2, 2850, 3900, 7, 45, 70)
DIRECT = (0, 2, 480, 5000, 7, 70, 101)
ROSTER = {(0, 2): 0}


class Prices(unittest.TestCase):
    def test_roundtrip(self):
        for n in (0, 1, 254, 255, 256, 384):
            row = {i: 2*i for i in range(n)}
            payload = encode(row)
            self.assertEqual(len(payload), 6*n+(3 if n >= 255 else 1))
            self.assertEqual(decode(payload), row)
            self.assertRaises(ValueError, decode, payload[:-1])
            self.assertRaises(ValueError, decode, payload+b"\0")
        self.assertRaises(ValueError, encode, {384: 9})
        self.assertRaises(ValueError, encode, {0: INF})
        self.assertRaises(ValueError, decode, b"\xff\0\0")
        self.assertRaises(ValueError, decode, b"\x02"+encode({0: 0})[1:]*2)

    def test_incremental(self):
        for order in permutations((FIRST, LAST, DIRECT)):
            cell = Cell(ROSTER)
            for leg in order:
                cell.add([leg, leg])
                full = join(cell.legs, ROSTER)
                self.assertEqual(cell.price, {j: v for j, v in enumerate(full) if v != INF})
            self.assertEqual(cell.proposals({}, True), {2: 100})
            self.assertEqual(cell.proposals({}, False), {0: 70, 1: 280, 2: 100})
            self.assertEqual(cell.proposals({2: 100}, True), {})

    def test_release_and_cross_cell_gap(self):
        cells = [Cell(ROSTER) for _ in range(8)]
        cells[1].add([FIRST])
        cells[2].add([LAST])
        self.assertEqual(join(cells[1].legs | cells[2].legs, ROSTER)[0], 70)
        self.assertEqual(publish(cells, {}, False, False), ({}, 7, 7))
        cells[2].add([FIRST])
        self.assertEqual(publish(cells, {}, True, False), ({}, 7, 7))
        cells[2].add([DIRECT])
        for reverse in (False, True):
            info = publish(cells, {}, True, reverse)
            self.assertEqual(info, ({2: 100}, 13, 43))
            self.assertEqual(publish(cells, info[0], True, reverse), ({2: 100}, 7, 7))
        fresh = [Cell(ROSTER) for _ in range(8)]
        self.assertEqual(publish(fresh, {}, True, False), ({}, 7, 7))
