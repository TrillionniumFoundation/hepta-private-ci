"""Synthetic authorization and single/multiple-choice tests of the known-contract comparator."""
import asyncio
from collections import Counter
from dataclasses import replace
import os
from unittest import TestCase, skipUnless

from ..connection.public import CONNECTION
from ..expand.runner import approve, episode
from ..expand.test_expand import demo, KEY
from ..expand.worker import handle, Reader
from .short import Capture, Internal, resolve
from .simulation import PARTS, add

OTHER = (CONNECTION, *KEY[1:])


class Rules(TestCase):
    def test_effective_choice(self):
        h = {("H", 1, 2): {(0, 1, 0): True}}
        self.assertEqual(resolve("G", 1, 2, [KEY], h), ("L", None))
        self.assertEqual(resolve("F", 1, 2, [KEY, OTHER], h), ("R", None))
        self.assertEqual(resolve("G", 1, 2, [KEY, OTHER], h, teach=False), ("R", None))
        self.assertEqual(resolve("G", 1, 2, [KEY, OTHER], h), ("H", h["H", 1, 2]))
        self.assertEqual(resolve("J", 1, 2, [KEY, OTHER], h)[1],
                         {(0, 1, 0): True, (1, 1, 1): False})

    def test_bound(self):
        service = Internal(None, demo())
        lease = approve(1)
        response, pending, fees = service.request(lease, [KEY], ["Q"])
        self.assertFalse(pending)
        self.assertEqual((len(response[0][1]), fees[1]), (9, 1))
        with self.assertRaises(PermissionError):
            service.more(lease, [0])
        response, pending, fees = service.request(approve(2), [KEY, OTHER], ["Q"]*2)
        self.assertFalse(pending)
        self.assertEqual([v is not None for _, v in response], [False, True])
        self.assertEqual(fees[1], 0)

    def test_denial(self):
        for flag in ("eager", "retain", "details", "review", "normal"):
            desk = Internal(None, demo())
            lease = replace(approve(1), **{flag: False})
            if flag in ("review", "normal"):
                with self.assertRaises(PermissionError):
                    desk.request(lease, [KEY], ["Q"])
                continue
            reply, active, work = desk.request(lease, [KEY], ["Q"])
            self.assertIsNone(reply[0][1])
            self.assertTrue(active)
            self.assertEqual(work[0], 0)
            if flag == "details":
                with self.assertRaises(PermissionError):
                    desk.more(lease, [0])
            else:
                self.assertEqual(desk.more(lease, [0])[1][0], 1)

    def test_cancel(self):
        desk = Internal(None, demo())
        lease = approve(1)
        reader = Reader()
        response, _, _ = desk.request(lease, [KEY, OTHER], ["Q"]*2)
        chosen = reader.choose(lease, [n for n, _ in response], "min", 0)
        reader.clear()
        with self.assertRaises(PermissionError):
            reader.finish(lease, [[k, response[k][1]] for k in chosen])
        self.assertIsNone(desk.entries)


@skipUnless(os.getenv("TEST_LOCAL_AGENT_TYPES") == "1", "offline SDK")
class Local(TestCase):
    def test_receipt(self):
        from ..trial import offline

        class Port:
            def __init__(self, handler):
                self.handler = handler

            def call(self, *cmd):
                return handle(self.handler, cmd)

        with offline():
            reader, desk = Port(Reader()), Port(Internal(None, demo()))
            blank = (KEY[0], "QZZ", "QQQ", KEY[-1])
            for ticket, (batch, code) in enumerate((([KEY], "single1"), ([blank], "single0"),
                        ([blank, OTHER], "wide1"), ([KEY, OTHER], "wide2"),
                        ([blank, blank], "wide0")), 1):
                probe = Capture(desk, "Q")
                output, wanted = asyncio.run(episode(probe, reader, demo(), batch, approve(ticket),
                                                     "L", None, "min", 0))
                self.assertEqual(list(probe.sent), wanted)
                groups = {k: Counter() for k in PARTS}
                add(groups, probe, wanted, output)
                self.assertEqual(groups[code]["batches"], 1)
