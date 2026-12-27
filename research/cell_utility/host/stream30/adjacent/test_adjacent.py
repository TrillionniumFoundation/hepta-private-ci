"""Synthetic permissions, exact matching and the information bound. No public archive."""
import asyncio
from collections import Counter
from dataclasses import astuple, replace
from itertools import product
import os
from types import SimpleNamespace
from unittest import TestCase, skipUnless

from ..connection.public import DIRECT, CONNECTION, answer
from ..expand.test_expand import demo, KEY
from ..reuse.service import Scope
from ..reuse.runner import run_batch
from .model import candidates, decide, features
from .study import summarize, Recorder
from .worker import Office

FOLLOW = (CONNECTION, *KEY[1:])


def fresh():
    db = demo()
    def direct(*args):
        return [SimpleNamespace(model_dump=lambda r=r: r) for r in answer(db, args, connect=False)]
    def transfer(*args):
        return [[SimpleNamespace(model_dump=lambda r=r: r) for r in route]
                for route in answer(db, args, connect=True)]
    desk = Office(SimpleNamespace(search_direct_flight=direct, search_onestop_flight=transfer), db)
    return desk, Scope(1, 1, 1, "full", "one", True, False, True, True)


def entitled():
    worker, scope = fresh()
    tag = astuple(scope)
    worker.command("open", tag)
    worker.command("read", tag, 1, (KEY,))
    worker.command("settle", tag, 1, True)
    return worker, scope


class Choices(TestCase):
    def test_flags(self):
        self.assertEqual(candidates((KEY, FOLLOW)), [])
        self.assertEqual(candidates((KEY, KEY)), [(FOLLOW, 0)])
        flags = (False, True, True)
        self.assertEqual([decide(m, flags, None) for m in "DAEBF"], [None, 0, 1, 1, None])
        self.assertIsNone(decide("H", flags, {}, grant=False))
        model = {features(flags)[0]: (4, 4)}
        self.assertEqual(decide("H", flags, model), 0)
        self.assertEqual(decide("H", flags, model, teach=False), 1)
        self.assertIsNone(decide("H", flags, {}))

    def test_ceiling(self):
        flags = (False, True)
        for labels in product(range(4), repeat=3):
            sets = [{i for i in range(2) if code & 1 << i} for code in labels]
            out = Counter(runners=3)
            groups, upper = summarize([(flags, wanted, None, (0, 0)) for wanted in sets], out)
            self.assertEqual(upper, [max([0]+[sum(1 if i in y else -1 for y in sets)
                                             for i in range(2)])]*3)
            self.assertEqual(out["available"], sum(map(bool, sets)))
            self.assertEqual(sum(x[0] for x in groups.values()), 3)


class Access(TestCase):
    def test_withdrawal(self):
        desk, scope = entitled()
        tag = astuple(scope)
        with self.assertRaises(PermissionError):
            desk.command("prepare", tag, 1, 0, False)
        desk.command("prepare", tag, 1, 0, True)
        with self.assertRaises(PermissionError):
            desk.command("read", astuple(replace(scope, read=False)), 2, (FOLLOW,))
        with self.assertRaises(PermissionError):
            desk.command("read", astuple(replace(scope, version=2)), 2, (FOLLOW,))
        desk.command("retire", tag)
        _, count, bill, _ = desk.command("read", tag, 2, (FOLLOW,))
        self.assertEqual(count[:3], [1, 0, 0])
        self.assertGreater(bill[0], 0)
        desk.command("settle", tag, 2, True)
        desk.command("release", tag)
        self.assertTrue(desk.idle())

    def test_lapse(self):
        desk, scope = entitled()
        tag = astuple(scope)
        desk.command("prepare", tag, 1, 0, True)
        self.assertGreater(desk.command("release", tag)[0], 0)
        self.assertTrue(desk.idle())
        with self.assertRaises(PermissionError):
            desk.command("read", tag, 2, (FOLLOW,))

    def test_once(self):
        desk, scope = entitled()
        tag = astuple(scope)
        desk.command("prepare", tag, 1, 0, True)
        for seq, expected in ((2, [1, 1, 0]), (3, [2, 0, 0])):
            _, count, _, _ = desk.command("read", tag, seq, (KEY, FOLLOW))
            self.assertEqual(count[:3], expected)
            desk.command("settle", tag, seq, True)
        desk.command("release", tag)
        self.assertTrue(desk.idle())


@skipUnless(os.getenv("TEST_LOCAL_AGENT_TYPES") == "1", "offline SDK")
class Flow(TestCase):
    def test_real_sdk(self):
        from ..trial import offline
        with offline():
            desk, scope = fresh()
            stamp = astuple(scope)
            desk.command("open", stamp)
            wire = Recorder(SimpleNamespace(call=desk.command), scope)
            a = asyncio.run(run_batch(wire, scope, 1, (KEY,), demo()))
            self.assertEqual(a["calls"], 1)
            desk.command("prepare", stamp, 1, 0, True)
            b = asyncio.run(run_batch(wire, scope, 2, (KEY, FOLLOW), demo()))
            self.assertEqual((b["prior"], b["calls"], b["scans"]), (1, 2, 1))
            desk.command("release", stamp)
            self.assertTrue(desk.idle())
