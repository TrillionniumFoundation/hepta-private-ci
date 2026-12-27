"""Tests for reservation, ordered evidence and owner-only synthetic release."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from .inbox import Delivery
from .ledger import Book


def seed(mode):
    b = Book(mode)
    for i in range(6):
        b.choose(i)
        b.release(i, 0)
    b.choose(0)
    b.release(6, 2)
    return b


class Cases(TestCase):
    def test_cap(self):
        for mode in "SB":
            b = seed(mode)
            self.assertTrue(b.choose(1).borrowed)
            self.assertTrue(b.choose(2).blocked)
            b.release(8, 2)
            self.assertEqual(b.credits, 0)
            b.release(7, 2)
            self.assertEqual(b.credits, 1 if mode == "S" else 2)
            self.assertTrue(b.choose(3).borrowed)
            self.assertEqual(b.choose(4).borrowed, mode == "B")

    def test_settle(self):
        for method, earned in [(0, 0), (3, 1), (2, 2)]:
            b = seed("B")
            b.choose(1)
            b.release(7, method)
            self.assertEqual(b.credits, earned)
            for index in (7, 10, -1, True):
                with self.assertRaises(ValueError):
                    b.release(index, method)
            self.assertEqual(b.credits, earned)

    def test_freeze(self):
        # The second arrival changes both the historical origin and current ordering.
        b = Book("B")
        for entry in (1, 1, 0, 0, 1, 1):
            b.choose(entry)
        for i, v in ((1, 1), (2, 0), (3, 2), (4, 4), (5, 0)):
            b.release(i, v)
        selected = b.choose(1)
        self.assertEqual((selected.local, selected.cross), (0, 0))
        b.release(0, 3)
        self.assertEqual(b.basis[1], 3)
        self.assertEqual(b.recent[1], 0)
        self.assertEqual(b.issued[6][1], selected)

    def test_no_rebinding(self):
        b = seed("B")
        choice = b.choose(1)
        self.assertEqual((choice.local, choice.offer), (0, 2))
        b.choose(1)
        b.release(8, 2)
        b.release(7, 2)
        self.assertEqual((b.recent[1], b.credits), (2, 2))

    def setUp(self):
        self.t = SimpleNamespace(unit="a", version=1, until=10**20, observe=True)
        self.inbox = Delivery("B", True, lambda: self.t)
        self.inbox.epoch(1)

    def stage(self):
        for i in range(9):
            self.t.unit = str(i)
            self.inbox.read(i % 6, ())
            self.inbox.confirmed(i % 6, int(i >= 6), ())
        self.assertEqual(len(self.inbox.queue), 1)

    def test_wrong(self):
        inbox = self.inbox
        with self.assertRaises(PermissionError):
            inbox.confirmed(0, 1, ())
        inbox.read(0, ())
        self.t.unit = "other"
        with self.assertRaises(PermissionError):
            inbox.confirmed(0, 1, ())
        self.t.unit = "a"
        with self.assertRaises(PermissionError):
            inbox.confirmed(1, 1, ())
        inbox.confirmed(0, 1, ())
        with self.assertRaises(PermissionError):
            inbox.confirmed(0, 1, ())
        with self.assertRaises(PermissionError):
            inbox.read(0, ())

    def test_withdraw(self):
        self.stage()
        box = self.inbox
        with self.assertRaises(PermissionError):
            box.deliver((1, "8"))
        box.clear()
        self.assertEqual(box.book.credits, 0)
        self.assertEqual(box.counts["purged"], 1)
        with self.assertRaises(ValueError):
            box.epoch(1)
        box.epoch(2)
        with self.assertRaises(PermissionError):
            box.deliver((1, "8"))
        self.assertEqual((box.book.credits, box.book.known), (1, {}))

    def test_expired(self):
        self.stage()
        box = self.inbox
        for i in range(9, 11):
            self.t.unit = str(i)
            box.read(i % 6, ())
        amount = box.book.credits
        with patch.object(__import__(Delivery.__module__, fromlist=["now"]), "now",
                          return_value=self.t.until):
            with self.assertRaises(PermissionError):
                box.deliver((1, "8"))
        self.assertEqual(box.book.credits, amount)
        self.assertNotIn(8, box.book.known)

    def test_late(self):
        self.stage()
        box = self.inbox
        for i in range(9, 12):
            self.t.unit = str(i)
            box.read(i % 6, ())
            if i == 10:
                box.confirmed(4, 2, ())
        self.assertEqual(list(box.book.known)[-2:], [10, 8])
        self.assertEqual(box.shift, 2)
        with self.assertRaises(PermissionError):
            box.deliver((1, "8"))
