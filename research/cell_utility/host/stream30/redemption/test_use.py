"""No paid or remote service. Only fresh synthetic receipts."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from .finite import DELAY, offered, extremes, verify
from .receipt import UsedBook, Verified
from .check import compare


class Cases(TestCase):
    def setUp(self):
        self.ticket = SimpleNamespace(version=1, unit="one", until=10**20, service=True, observe=True)
        self.v = Verified("U", lambda: self.ticket)
        self.v.epoch(1)
        self.key = (1, "one")

    def test_witness(self):
        values = (1, 1, 0, 0, 0, 0)
        for mode, peak in (("B", 2), ("U", 1)):
            h, ch = offered(values, DELAY, [0]*6, mode)
            x = extremes(values, h, ch)
            self.assertEqual(x[4], peak)
            verify(values, h, ch, x)

    def test_independent_clocks(self):
        y = [0, 0, 0, 0]
        h, ch = [0, 1, 0, 0], [False]*4
        x = extremes(y, h, ch)
        self.assertEqual(x, (0, 0, -1, 3, 0, 3))
        verify(y, h, ch, x)

    def test_wrong_receipt(self):
        v = self.v
        v.read(0, ())
        with self.assertRaises(PermissionError):
            v.stage((1, "other"), 0, 2, False)
        with self.assertRaises(PermissionError):
            v.stage(self.key, 0, 2, True)
        with self.assertRaises(PermissionError):
            v.confirmed(0, 2, ())
        v.stage(self.key, 0, 2, False)
        with self.assertRaises(PermissionError):
            v.confirmed(0, 3, ())
        with self.assertRaises(PermissionError):
            v.stage(self.key, 0, 2, False)
        v.confirmed(0, 2, ())
        with self.assertRaises(PermissionError):
            v.confirmed(0, 2, ())
        self.assertEqual(v.counts["immediate"], 1)

    def test_canceled(self):
        self.v.read(0, ())
        self.v.stage(self.key, 0, 3, False)
        self.v.clear()
        with self.assertRaises(PermissionError):
            self.v.confirmed(0, 3, ())
        self.assertTrue(self.v.book.locked)
        self.assertFalse(self.v.facts)
        self.assertEqual(self.v.counts["removed"], 1)

    def test_expiry(self):
        v = self.v
        v.read(0, ())
        with patch.object(__import__(Verified.__module__, fromlist=["now"]), "now",
                          return_value=self.ticket.until):
            with self.assertRaises(PermissionError):
                v.stage(self.key, 0, 3, False)
        self.assertFalse(v.facts)

    def test_missed(self):
        for mode in "UB":
            for hit in (True, False):
                b = UsedBook(mode)
                for i in range(3):
                    b.choose(i)
                    b.settle(i, 0, False)
                b.choose(0)
                b.settle(3, 1, False)
                self.assertTrue(b.choose(1).borrowed)
                with self.assertRaises(ValueError):
                    b.settle(4, 2, True)
                b.settle(4, 1, hit)
                self.assertEqual(b.credits, 2 if hit or mode == "B" else 1)

    def test_party(self):
        current = [(1, 2, 2, 2, False, 7, 8, 5)]*2
        ref = [(1, 2, 2, 2, True, 4, 3, 3)]*2
        c = compare(current, ref, "U")
        self.assertEqual((c["same_loss"], c["peak"], c["whole_over"]), (2, 0, 1))
        self.assertEqual(c["same_receipt"], 6)
        with self.assertRaises(AssertionError):
            compare([(1, 2, 2, 1, False, 7, 8, 5)]*2, ref, "U")
