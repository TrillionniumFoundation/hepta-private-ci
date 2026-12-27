"""A single authorized local pipe pair, deliberately different arrival orders."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter_ns as now
from unittest import TestCase

from ..amortize.study import Reference
from ..clockwork.bridge import payload
from ..consume.local import Approval
from ..crossover.study import tasks
from ..lookup.index import Kernel, oracle
from .pipe import Consumer
from .study import MODES, order


class Gate(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        source = Reference(256, 180320)
        row = oracle(source, next(tasks(0, "common")), approved=True)
        self.expected = row.expected
        k = row.key
        self.claim = ["a", row.context, vars(k), 1, row.points]
        self.t = Approval("a", k.site, 1, True, True, now()+10**10)
        self.header = ["a", k.site, 1, k.method, self.t.until]
        self.data = payload(Kernel(256).compute(source.slabs[k.site, 1],
                                                source.probes[k.site, 1][k.method], None))

    def test_schedule(self):
        for i in range(6):
            for kind in ("common", "separate"):
                self.assertCountEqual(order(i, kind, 12), MODES)

    def test_post(self):
        c = Consumer(self.path, 256, 0, "common", "QM", 5)
        try:
            _, due = c.call("arm", vars(self.t))
            value = c.call("claim", self.claim)
            self.assertEqual((value[0], value[5]), (self.expected, "missing"))
            c.call("table", self.header, self.data)
            self.assertEqual(c.call("claim", self.claim)[0], self.expected)
        finally:
            counts, _, _ = c.close()
        self.assertEqual([counts[n] for n in ("served", "claimed", "repeat", "post_ack")], [1]*4)
        self.assertGreater(counts["arrivals"][0], due)

    def assignment(self, revoke):
        c = Consumer(self.path, 256, 0, "common", "QM", 160)
        event = Event()
        send = c.send

        def notify(op, args, table):
            result = send(op, args, table)
            if op == "claim":
                event.set()
            return result

        c.send = notify
        try:
            _, due = c.call("arm", vars(self.t))
            with ThreadPoolExecutor(1) as other:
                pending = other.submit(c.call, "claim", self.claim)
                self.assertTrue(event.wait(5))
                c.call("table", self.header, self.data)
                if revoke:
                    c.set_scope(revoke)
                self.assertLess(now(), due)
                msg = pending.result(3)
                self.assertGreaterEqual(now(), due)
        finally:
            counts, _, _ = c.close()
        self.assertEqual(counts["parked"], 1)
        self.assertEqual(counts["during_wait"], 1)
        self.assertLessEqual(counts["arrivals"][0], due)
        return msg, counts

    def test_claim_before_table(self):
        msg, counts = self.assignment(None)
        self.assertEqual((msg[0], msg[5]), (self.expected, "taken"))
        self.assertNotIn("direct", counts)

    def test_claim_then_stop(self):
        msg, counts = self.assignment("off")
        self.assertIsNone(msg)
        self.assertEqual(counts["denied"], 1)
        self.assertNotIn("claimed", counts)

    def test_claim_then_preview_removed(self):
        msg, counts = self.assignment("no_preview")
        self.assertEqual((msg[0], msg[5]), (self.expected, "invalid"))
        self.assertEqual(counts["direct"], 1)

    def test_replay(self):
        c = Consumer(self.path, 256, 0, "common", "QM", 5)
        try:
            c.call("arm", vars(self.t))
            self.assertIsNone(c.call("claim", ["b", *self.claim[1:]]))
            expected = c.call("claim", self.claim)
            self.assertEqual(c.call("claim", self.claim)[:6], expected[:6])
            c.set_scope("off")
            self.assertIsNone(c.call("claim", self.claim))
        finally:
            counts, _, _ = c.close()
        self.assertEqual((counts["claimed"], counts["repeat"], counts["declined"]), (1, 1, 2))
