"""Local typed messages and a real independent process. No external model or task."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, sleep
import unittest

from ..amortize.study import Reference
from ..consume.local import Approval
from ..crossover.study import tasks
from ..lookup.index import Kernel, oracle
from .bridge import Child, payload
from .pipe import Stream, encode
from .worker import Subscriber


class Local(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        (self.folder/"scope").write_text("open", encoding="ascii")
        self.row = oracle(Reference(256, 180320), next(tasks(0, "common")), approved=True)
        self.t = Approval("demo", self.row.key.site, 1, True, True, now()+10**10)
        self.rights = dict(script=True, demand=True, preview=True)
        self.args = [256, 0, "common", "QE", 100, self.rights, str(self.folder), []]
        self.k = self.row.key

    def offer(self, actor, *, expired=False, same=True):
        k = self.k
        j = k.method if same else (k.method+1) % 6
        table = Kernel(256).compute(actor.source.slabs[k.site, 1], actor.source.probes[k.site, 1][j],
                                    None)
        actor.receive(["demo", k.site, 1, j, 0 if expired else self.t.until], payload(table))
        actor.due = now()
        actor.serve()

    def test_partial(self):
        c = Stream(*os.pipe())
        try:
            packet = encode([0, "table", []], b"x\n")
            os.write(c.writer, packet[:-1])
            self.assertIsNone(c.get(now()+1000000))
            os.write(c.writer, packet[-1:])
            self.assertEqual(c.get(), ([0, "table", []], b"x\n"))
        finally:
            c.close()

    def test_rights(self):
        self.rights["script"] = False
        with self.assertRaises(ValueError):
            Subscriber(self.args)
        self.rights["script"] = True
        self.args[3] = "U"
        with self.assertRaises(ValueError):
            Subscriber(self.args)

    def test_shape(self):
        s = Subscriber(self.args)
        s.arm(vars(self.t))
        with self.assertRaises(ValueError):
            s.receive(["demo", self.k.site, 1, self.k.method, self.t.until], b"x"*8)
        self.assertIsNone(s.card)
        self.rights["preview"] = False
        with self.assertRaises(ValueError):
            self.offer(s)

    def test_card(self):
        for expected in ("taken", "wrong", "invalid"):
            with self.subTest(expected=expected):
                s = Subscriber(self.args)
                s.arm(vars(self.t))
                self.offer(s, expired=expected == "invalid", same=expected != "wrong")
                self.assertEqual((s.answer[0], s.answer[3]), (self.row.expected, expected))
                self.assertEqual(s.tally["direct"], int(expected != "taken"))

    def test_revoked(self):
        s = Subscriber(self.args)
        s.arm(vars(self.t))
        (self.folder/"scope").write_text("off", encoding="ascii")
        self.offer(s)
        self.assertIsNone(s.answer)
        self.assertIsNone(s.card)

    def test_issue(self):
        s = Subscriber(self.args)
        s.arm(vars(self.t))
        with self.assertRaises(ValueError):
            s.epoch(2)
        with self.assertRaises(ValueError):
            s.arm(vars(self.t))
        with self.assertRaises(ValueError):
            s.serve()

    def test_early_claim(self):
        c = Child(self.folder, 256, 0, "common", "G", 35)
        try:
            _, due = c.call("arm", vars(self.t))
            args = ["demo", self.row.context, vars(self.k), 1, self.row.points]
            reply = c.call("claim", args)
            self.assertEqual(reply[0], self.row.expected)
            self.assertGreaterEqual(reply[2], due)
            self.assertIsNone(c.call("claim", args[:3]+[True, self.row.points]))
            self.assertEqual(reply[:6], c.call("claim", args)[:6])
            c.set_scope("off")
            self.assertIsNone(c.call("claim", args))
        finally:
            counts, _, pipe = c.close()
        self.assertEqual(list(map(counts.get, ("served", "claimed", "repeat", "declined"))),
                         [1, 1, 1, 2])
        self.assertTrue(pipe["sent"] and pipe["read"])

    def test_late(self):
        c = Child(self.folder, 256, 0, "common", "QE", 20)
        try:
            _, due = c.call("arm", vars(self.t))
            sleep(.12)
            resume = now()
            ref, k = Reference(256, 180320), self.k
            table = Kernel(256).compute(ref.slabs[k.site, 1], ref.probes[k.site, 1][k.method], None)
            c.call("table", ["demo", k.site, 1, k.method, self.t.until], payload(table))
            x = c.call("claim", ["demo", self.row.context, vars(k), 1, self.row.points])
            self.assertEqual((x[0], x[5]), (self.row.expected, "late"))
            self.assertTrue(due <= x[2] <= x[3] < resume < x[4])
        finally:
            c.close()
