"""Boundary qualification for dyadic multiplication-free dispatch."""

import copy
import tempfile
import unittest
from pathlib import Path

import lower

import ticketing as ht
from market_joint import BUY, STOP, UNIT, Asset, record, reference


class TestTicket(unittest.TestCase):
    def test_boundaries(self):
        lower.check_toolchain()
        alloc = {}
        for b, count in enumerate((1, 19234, UNIT // 2, UNIT - 1)):
            alloc[Asset(b, "S", STOP)] = count
            alloc[Asset(b, "E", BUY)] = UNIT - count
        rows = record(alloc)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            receipt = ht.build(folder, "unequal", rows, "R")
            unit = ht.Dispatcher(folder, "unequal", rows, "R", receipt)
            for i, (b, k) in enumerate(
                zip(range(4), (1, 19234, UNIT // 2, UNIT - 1), strict=True)
            ):
                self.assertEqual(unit.choose(b, k - 1), (2 * i, Asset(b, "S", STOP)))
                self.assertEqual(unit.choose(b, k), (2 * i + 1, Asset(b, "E", BUY)))
            for b, t in (
                (-1, 0),
                (0, -1),
                (4, 0),
                (0, UNIT),
                (0, True),
                (False, 0),
                (0, 1 << 64),
                (0, 2.5),
            ):
                with self.assertRaises(ValueError):
                    unit.choose(b, t)
            switched = copy.deepcopy(rows)
            switched[1][1] = "M"
            with self.assertRaises(ValueError):
                ht.Dispatcher(folder, "unequal", switched, "R", receipt)
            changed = copy.deepcopy(rows)
            changed[2][3] -= 1
            changed[3][3] += 1
            with self.assertRaises(ValueError):
                ht.Dispatcher(folder, "unequal", changed, "R", receipt)
            with self.assertRaises(ValueError):
                ht.ranges(rows[::-1], "R")

    def test_ref(self):
        segments = ht.ranges(record(reference()), "REF")[1]
        self.assertEqual(sum(r[3] - r[2] for r in segments), 4 * UNIT)
        with self.assertRaises(ValueError):
            ht.ranges(record(reference())[:-1], "REF")
