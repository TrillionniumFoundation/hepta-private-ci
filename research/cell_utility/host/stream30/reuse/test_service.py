"""Verify synthetic key separation, cancellation, and independent count-only output."""
import asyncio
from dataclasses import replace
import os
from types import SimpleNamespace
from unittest import TestCase, skipUnless

from ..connection.public import DIRECT, CONNECTION
from .service import Ledger, Scope, count_only
from .worker import respond


def ledger():
    fake = SimpleNamespace(search_direct_flight=lambda *args: [],
                           search_onestop_flight=lambda *args: [])
    return Ledger(fake, {})


def scope(n):
    return Scope(n, 1, 1, "full", "one", True, True, True, True)


KEY = (DIRECT, "QZZ", "ZZQ", "2024-05-12")


class Cache(TestCase):
    def test_refuse(self):
        active, old = ledger(), scope(1)
        active.open(old)
        active.request(old, 1, (KEY,))
        with self.assertRaises(ValueError):
            active.request(old, 2, (KEY,))
        active.settle(old, 1, True)
        self.assertIn(KEY, active.keep)
        with self.assertRaises(ValueError):
            active.request(old, 1, (KEY,))
        with self.assertRaises(PermissionError):
            active.request(replace(old, version=2), 2, (KEY,))
        active.open(scope(2))
        self.assertFalse(active.keep)
        with self.assertRaises(PermissionError):
            active.request(old, 2, (KEY,))
        active.request(scope(2), 1, (KEY,))
        active.close()
        with self.assertRaises(PermissionError):
            active.settle(scope(2), 1, True)

    def test_scope_capacity(self):
        active, current = ledger(), scope(1)
        active.open(current)
        for i in range(1, 7):
            a = (*KEY[:-1], "2024-05-1"+str(i))
            values, charge = active.request(current, i, (a, a, (CONNECTION, *a[1:])))
            self.assertEqual((values, charge[:3]), (["[]"]*3, [2, 0, 1]))
            self.assertEqual(active.settle(current, i, True)[0], 1)
        self.assertEqual(next(iter(active.keep))[0], CONNECTION)

    def test_empty(self):
        active, current = ledger(), scope(1)
        active.open(current)
        active.request(current, 1, (KEY,))
        active.settle(current, 1, True)
        self.assertEqual(active.request(current, 2, (KEY,))[1][:3], [0, 1, 0])
        self.assertEqual(active.settle(current, 2, False), (0, 0))
        self.assertFalse(active.keep)

    def test_count(self):
        def row(start, end, dep, arr, day):
            return dict(origin=start, destination=end, scheduled_arrival_time_est=arr,
                        scheduled_departure_time_est=dep, dates={day: {"status": "available"}})
        data = {1: row("QZZ", "QQQ", "22", "02+1", KEY[-1]),
                2: row("QQQ", "ZZQ", "03", "10", "2024-05-13"),
                3: row("QZZ", "ZZQ", "10", "20", KEY[-1])}
        self.assertEqual(count_only(data, KEY), 1)
        self.assertEqual(count_only(data, (CONNECTION, *KEY[1:])), 1)
        data[2]["scheduled_departure_time_est"] = "01"
        self.assertEqual(count_only(data, (CONNECTION, *KEY[1:])), 0)


@skipUnless(os.getenv("TEST_LOCAL_AGENT_TYPES") == "1", "opt-in offline Runner only")
class Local(TestCase):
    def test_real_sdk(self):
        from ..trial import offline
        from .study import controls

        class Wire:
            def __init__(self):
                self.worker = ledger()

            def call(self, *cmd):
                try:
                    return respond(self.worker, cmd)
                except PermissionError:
                    return "denied"

        with offline():
            checked, _ = asyncio.run(controls(Wire(), {}))
            self.assertEqual(sum(x["runners"] for x in checked.values()), 10)
