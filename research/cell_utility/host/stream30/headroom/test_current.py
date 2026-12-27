"""Only synthetic current-ticket authority and fixed clock examples."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from ..consume.local import Approval
from . import admission
from .admission import Book, Window
from .finite import compare


class Current(TestCase):
    def setUp(self):
        self.ticket = Approval("x", 2, 1, True, True, 30_000_000)

    def test_denied(self):
        win = Window("H")
        win.attach(self.ticket, 0, 5_000_000, schedule=False)
        with patch.object(admission, "now", side_effect=RuntimeError("no clock")):
            self.assertFalse(win.allowed(self.ticket))
        self.assertEqual(win.rows[-1][3:], [None, None])

    def test_wrong_scope(self):
        win = Window("D")
        win.attach(self.ticket, 0, 5_000_000, schedule=True)
        with patch.object(admission, "now", side_effect=RuntimeError("no clock")):
            for bad in (dict(unit="other"), dict(version=2), dict(site=3), dict(service=False),
                        dict(observe=False), dict(until=self.ticket.until-1)):
                self.assertFalse(win.allowed(replace(self.ticket, **bad)))
            win.remove()
            self.assertFalse(win.allowed(self.ticket))

    def test_expiry(self):
        w = Window("H")
        w.attach(self.ticket, 0, 5_000_000, schedule=True)
        with patch.object(admission, "now", return_value=self.ticket.until):
            self.assertFalse(w.allowed(self.ticket))
        self.assertIsNone(w.rows[-1][3])

    def test_exact_cut(self):
        for stamp, expected in ((3_500_000, True), (3_500_001, False)):
            w = Window("H")
            w.attach(self.ticket, 0, 5_000_000, schedule=True)
            with patch.object(admission, "now", return_value=stamp):
                self.assertEqual(w.allowed(self.ticket), expected)
                with self.assertRaises(PermissionError):
                    w.allowed(self.ticket)

    def test_prior(self):
        for ms, at, fixed, physical in ((3, 200, False, True), (5, 4_500_000, True, False)):
            for path, expected in (("F", fixed), ("H", physical)):
                w = Window(path)
                w.attach(self.ticket, 0, ms*1_000_000, schedule=True)
                with patch.object(admission, "now", return_value=at):
                    self.assertEqual(w.allowed(self.ticket), expected)

    def test_no_occupation(self):
        b = Book("H", lambda: False)
        for i in range(6):
            self.assertIsNone(b.choose(i).offer)
            b.settle(i, 0, False)
        for i in range(2):
            self.assertIsNone(b.choose(i).offer)
            b.settle(i+6, 1, False)
        self.assertEqual((b.left, b.credits, b.shift), (2, 1, 1))
        b.permit = lambda: True
        self.assertEqual(b.choose(2).offer, 1)
        self.assertEqual((b.left, b.credits), (1, 0))
        b.settle(8, 1, True)
        self.assertEqual((b.left, b.credits), (2, 2))
        with self.assertRaises(ValueError):
            b.settle(8, 1, True)
        b.discard()
        self.assertIsNone(b.choose(3).offer)

    def test_examples(self):
        ok = (0,)*6
        room = (0, 0, 2, 2, 2, 2)
        self.assertEqual(compare(ok, room, False), (0, 3))
        self.assertLess(compare(ok, (2,)*6, False, (False, False, True, True, True, True))[0], 0)

    def test_no_schedule_access(self):
        for path in "PLAZ":
            w = Window(path)
            with patch.object(admission, "now", side_effect=RuntimeError("forbidden clock")):
                self.assertTrue(w.allowed(self.ticket))
