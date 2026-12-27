"""State and process checks for synthetic occupations, including unconfirmed consumption."""
from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from .book import Probes, Inbox
from .finite import run, verify
from .worker import BudgetArm, FLOOR_NS


def start(mode="T"):
    b = Probes(mode)
    for i in range(6):
        assert b.choose(i).offer is None
        b.settle(i, 0, False)
    return b


class TestProbes(TestCase):
    def test_exhaustive(self):
        summary = verify()
        for mode in summary:
            for i, counts in enumerate(summary[mode]):
                self.assertEqual(sum(counts), 9**(i+1))
                if i:
                    self.assertGreater(counts[-1], 0)
        for size in range(1, 5):
            for pos in (False, True):
                raw = [0]*3
                for row in product(tuple(product(range(3), repeat=2)), repeat=size):
                    s, v, h, fixed, peak = run(row, pos)
                    raw[v-h] += 1
                self.assertEqual(raw, summary["refund" if pos else "fixed"][size-1])

    def test_fixed(self):
        for mode in "FTPA":
            b = start(mode)
            for i in range(6):
                success = mode != "F" or i < 2
                self.assertEqual(b.choose(i).offer is not None, success)
                b.settle(6+i, 0, success)
            self.assertEqual(b.left, 0 if mode == "F" else 2)

    def test_no_approval(self):
        b = start()
        b.choose(0)
        b.choose(1)
        self.assertIsNone(b.choose(2).offer)
        self.assertEqual(b.left, 0)
        with self.assertRaises(ValueError):
            b.settle(8, 1, True)
        self.assertEqual(b.left, 0)
        b.settle(6, 0, True)
        with self.assertRaises(ValueError):
            b.settle(6, 0, True)
        self.assertEqual(b.left, 1)
        self.assertEqual(b.choose(3).offer, 0)

    def test_credit_not_borrowed(self):
        b = start()
        b.choose(0)
        b.settle(6, 1, False)
        self.assertTrue(b.choose(1).borrowed)
        b.settle(7, 1, False)
        self.assertEqual((b.left, b.credits), (0, 1))
        self.assertFalse(b.choose(2).borrowed)
        self.assertEqual((b.left, b.credits), (0, 1))
        self.assertIsNone(b.issued[8][1].offer)
        b.settle(8, 0, False)
        self.assertIn(8, b.known)

    def test_delayed(self):
        b = start()
        b.choose(0)
        b.choose(1)
        b.settle(7, 0, True)
        b.choose(2)
        self.assertIsNone(b.choose(3).offer)
        b.settle(6, 0, True)
        self.assertIsNotNone(b.choose(4).offer)
        self.assertEqual(b.left, 0)
        b.discard()
        self.assertIsNone(b.choose(5).offer)
        self.assertTrue(b.locked)

    def test_scoped(self):
        t = SimpleNamespace(version=1, unit="x", until=10**20, service=True, observe=True)
        gate = Inbox("P", lambda: t)
        gate.epoch(1)
        gate.read(0, ())
        gate.stage((1, "x"), 0, 1, False)
        gate.confirmed(0, 1, ())
        t.unit = "y"
        self.assertEqual(gate.read(0, ()), 1)
        with self.assertRaises(PermissionError):
            gate.stage((1, "x"), 0, 1, True)
        gate.stage((1, "y"), 0, 1, True)
        self.assertEqual(gate.book.left, 1)
        with self.assertRaises(PermissionError):
            gate.confirmed(0, 0, ())
        gate.clear()
        self.assertEqual(gate.book.left, 0)
        with self.assertRaises(PermissionError):
            gate.confirmed(0, 1, ())
        self.assertFalse(gate.book.known)
        gate.epoch(2)
        self.assertEqual(gate.book.left, 2)
        with self.assertRaises(PermissionError):
            gate.read(0, ())

    def test_floor(self):
        from . import worker
        obj = BudgetArm.__new__(BudgetArm)
        obj.guarded = True
        with patch.object(worker, "now", return_value=50), patch.object(
                worker.Resident, "preview", return_value=(7, 2, 1)) as perform:
            self.assertEqual(obj.preview(None, 50+FLOOR_NS-1, 10**12), (0, 0, 0))
            self.assertEqual(obj.preview(None, 10**12, 50+FLOOR_NS-1), (0, 0, 0))
            perform.assert_not_called()
            self.assertEqual(obj.preview(None, 10**12, 50+FLOOR_NS), (7, 2, 1))
            obj.guarded = False
            self.assertEqual(obj.preview(None, 10**12, 50+1), (7, 2, 1))
        self.assertEqual(perform.call_count, 2)
