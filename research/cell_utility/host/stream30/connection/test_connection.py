"""Synthetic data only. No archive or public schedule needed."""
import asyncio
from collections import Counter
import os
from types import SimpleNamespace as Box
from unittest import TestCase, skipUnless
from unittest.mock import patch

from .archive import independently, project
from .model import Rule, allow, decide
from .public import answer, DIRECT, CONNECTION
from .worker import Clock, Desk


def batch(method, day="2024-05-12"):
    return dict(role="assistant", tool_calls=[dict(id="r", name=method, arguments=dict(
        origin="QZZ", destination="ZZQ", date=day))])


class Unit(TestCase):
    def test_order(self):
        start = [batch(DIRECT), dict(role="tool", id="r", error=False)]
        yes = [batch(CONNECTION)]
        for tail, wanted in ((yes, True), ([dict(role="user"), *yes], False),
                             ([batch(CONNECTION, "2024-05-13")], False), ([], False)):
            _, item = project(start+tail)
            self.assertEqual(item[-1], wanted)
            self.assertEqual(independently(start+tail, item[0]), wanted)
        self.assertEqual(project([batch("cancel_reservation"), *start])[0], "boundary")
        self.assertEqual(project(start[:1])[0], "unconfirmed")
        start[0]["tool_calls"] *= 2
        self.assertEqual(project(start)[0], "parallel")

    def test_learner(self):
        x = (0, 0, 1, 0)
        pairs = [(x, False)]*4+[((1, 0, 1, 0), True)]*3
        self.assertEqual(Rule("K", pairs).counts(x), {1: 3, 0: 4})
        self.assertEqual(Rule("M", pairs).counts((1, 0, 0, 0)), {1: 3})
        self.assertIsNone(Rule("C", pairs).tune([])[0])
        self.assertEqual(Rule("B", ()).tune([])[0], "D")
        grants = allow()
        grants.learn = False
        self.assertEqual(decide("M", {"E": Rule("E", ())}, {}, x, grants), ("E", True))
        grants.prepare = False
        self.assertFalse(decide("M", {}, {}, x, grants)[1])

    def test_reference(self):
        def leg(a, b, start, arrive, when):
            return dict(origin=a, destination=b, flight_number="fixture",
                        scheduled_departure_time_est=start, scheduled_arrival_time_est=arrive,
                        dates={when: dict(prices={}, available_seats={}, status="available")})
        day = "2024-05-12"
        db = {1: leg("QZZ", "QQQ", "17", "03+1", day),
              2: leg("QQQ", "ZZQ", "08", "12", "2024-05-13")}
        key = "QZZ", "ZZQ", day
        self.assertEqual(answer(db, key, connect=False), [])
        self.assertEqual(len(answer(db, key, connect=True)), 1)
        db[2]["scheduled_departure_time_est"] = "01"
        self.assertEqual(answer(db, key, connect=True), [])

    def test_approval(self):
        from . import worker
        service = Box(search_direct_flight=lambda *k: [], search_onestop_flight=lambda *k: [])
        with patch.object(worker, "prepare", return_value=(service, {})):
            desk = Desk(None)
        key = ("QZZ", "ZZQ", "2024-05-12")
        with self.assertRaises(ValueError):
            desk.send(["direct", 1, key, False, True])
        desk.send(["direct", 1, key, True, True])
        with self.assertRaises(ValueError):
            desk.send(["prepare", 1, False])
        desk.send(["prepare", 1, True])
        with self.assertRaises(ValueError):
            desk.send(["take", 2, True, True])
        with self.assertRaises(ValueError):
            desk.send(["take", 1, False, True])
        self.assertFalse(desk.send(["take", 1, True, False])[0])
        with self.assertRaises(ValueError):
            desk.send(["take", 1, True, True])
        desk.send(["end", 1])
        self.assertTrue(desk.done())


@skipUnless(os.getenv("TEST_LOCAL_AGENT_TYPES") == "1", "opt-in local SDK")
class Actual(TestCase):
    def test_runners(self):
        from ..trial import offline
        from . import worker
        from .session import controls

        class Local:
            def __init__(self, handler):
                self.handler = handler

            def call(self, *cmd):
                return self.handler.send(cmd)

            def put(self, *cmd):
                self.value = self.call(*cmd)

            def get(self):
                return self.value

        service = Box(search_direct_flight=lambda *k: [], search_onestop_flight=lambda *k: [])
        key = ("QZZ", "ZZQ", "2024-05-12")
        cases = [(key, (0, 0), flag) for flag in (False, True)]
        with offline(), patch.object(worker, "prepare", return_value=(service, {})), patch.object(
                worker, "load", return_value=({"first": cases}, {"first": Counter()})):
            desk, gate = Desk(None), Clock(None)
            result = asyncio.run(controls(Local(desk), Local(gate), gate.metadata,
                                          {k: Rule(k, ()) for k in "ADE"}, {}))
            self.assertEqual(result["scanned"], 2)
            self.assertTrue(desk.done() and gate.done())
