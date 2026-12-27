"""Synthetic only. Offers and speculative work carry no right to skip a new check."""
from secrets import token_hex
from unittest import TestCase

from ..dispatch import test_compact as structures
from ..trial import NAMES
from .cards import Desk, accounting
from .report import edges, grid


class Held(TestCase):
    teach = structures.Transactions.teach

    def setUp(self):
        structures.Transactions.setUp(self)
        self.desk = Desk(self.host, self.study.source, self.study.view)
        self.desk.prepare()
        self.desk.build_all()
        self.addCleanup(self.desk.discard)

    def start(self):
        self.desk.register("P", self.agent, token_hex(32))
        self.assertEqual(set(self.desk.samples), {0})
        self.assertTrue(self.desk.reserved)
        self.assertTrue(all(not v.used for _, v in self.desk.reserved.values()))

    def test_pending_then_release(self):
        self.start()
        d = self.desk
        d.demand(0, NAMES["fixture_tick"], approved=True)
        before = dict(d.card_done)
        d.demand(0, NAMES["fixture_tick"], approved=True)
        self.assertEqual(d.card_done, before)
        d.outputs(0, self.seq[:3])
        self.assertNotIn(4, d.samples)
        self.assertEqual(d.used_forecasts, 0)
        d.outputs(2, self.seq[2:4])
        self.assertEqual(d.samples[4][1], "reply")
        self.assertEqual(d.used_forecasts, 1)
        d.outputs(0, self.seq[:4])
        self.assertEqual(d.used_forecasts, 1)
        d.demand(4, "reply", approved=True)
        self.assertTrue(all(x.used for x in d.preview.values()))

    def test_confirmation_after_revoke(self):
        self.start()
        d = self.desk
        self.assertEqual(self.host.withdraw(self.study.source), 2)
        with self.assertRaises(PermissionError):
            d.demand(0, NAMES["fixture_tick"], approved=True)
        self.assertFalse(d.bank or d.reserved or d.book.labels or d.preview or d.card_done)

    def test_expired_before_release(self):
        self.start()
        self.tick = 81
        with self.assertRaises(PermissionError):
            self.desk.outputs(0, self.seq[:4])
        self.assertFalse(self.desk.reserved or self.desk.samples or self.desk.book.labels)

    def test_version_change_and_wrong_label(self):
        self.start()
        d = self.desk
        d.demand(0, NAMES["fixture_scan"], approved=True)
        self.assertEqual(d.fallback, 1)
        self.assertGreaterEqual(accounting(d.created)["unused"], 1)
        self.teach()
        with self.assertRaises(ValueError):
            d.demand(0, NAMES["fixture_scan"], approved=True)
        self.assertFalse(d.bank or d.reserved or d.book.labels)

    def test_rejected_local_check(self):
        self.start()
        with self.assertRaises(ValueError):
            self.desk.demand(0, "reply")
        self.assertFalse(self.desk.claimed or self.desk.reserved)


class Outcomes(TestCase):
    def test_strict_edges(self):
        stamp = dict(dispatch=2, output=8, verified=9, arrived=8, hint=3, right=True)
        one = [dict(stamps=[stamp])]
        result = edges(one, [dict(stamps=[dict(stamp, output=3)])], [0])
        self.assertEqual(result["output"], [0, 0])
        self.assertEqual(edges(one, one, [0])["output"], [1, 0])
        self.assertEqual(edges(one, one, [0])["dispatch"], [0, 0])

    def test_grid(self):
        cases = list(grid(5, (0, 40, 250, 1000)))
        self.assertEqual(len(cases), 200)
        self.assertEqual(len(set(cases)), 200)
        self.assertEqual(sum(delay*3 for _, _, delay, _ in cases), 193500)
