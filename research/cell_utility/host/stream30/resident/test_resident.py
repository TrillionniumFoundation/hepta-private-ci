"""Verify one-shot vectors, cancellation and isolation in a shared local process."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter_ns as now, sleep
from unittest import TestCase

from ..amortize.study import Reference
from ..consume.local import Approval
from ..crossover.study import tasks
from ..lookup.index import oracle
from .link import Session
from .worker import Arm


class Cases(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        (self.folder/"scope").write_text("open", encoding="ascii")
        self.source = Reference(256, 180320)
        self.row = oracle(self.source, next(tasks(0, "common")), approved=True)
        k = self.row.key
        self.t = Approval("case", k.site, 1, True, True, now()+10**10)
        self.claim = [self.t.unit, self.row.context, vars(k), 1, self.row.points]
        self.header = [self.t.unit, k.site, 1, k.method, self.t.until]
        self.rights = dict(script=True, demand=True, preview=True)

    def create(self):
        a = Arm(self.source, 0, "common", self.folder, ["Q", 200, self.rights, []])
        self.addCleanup(a.end)
        a.arm(vars(self.t))
        return a

    def test_rights(self):
        self.rights["preview"] = False
        with self.assertRaises(ValueError):
            self.create()

    def test_repeated(self):
        a = self.create()
        a.receive(self.header, b"")
        with self.assertRaises(ValueError):
            a.receive(self.header, b"")

    def test_wrong(self):
        a = self.create()
        self.header[3] = (self.header[3]+1) % 6
        a.receive(self.header, b"")
        a.future.result(3)
        a.due = now()
        a.serve()
        self.assertEqual(a.answer[0], self.row.expected)
        self.assertEqual(a.answer[-1], "wrong")
        self.assertEqual(a.tally["direct"], 1)

    def test_busy(self):
        a = self.create()
        stop = Event()
        wait = a.pool.submit(stop.wait, 2)
        a.receive(self.header, b"")
        a.due = now()
        try:
            a.serve()
            self.assertEqual(a.answer[-1], "busy")
            self.assertFalse(wait.done())
        finally:
            stop.set()
        self.assertEqual(a.answer[0], self.row.expected)

    def test_expiry(self):
        a = self.create()
        self.header[-1] = now()-1
        a.receive(self.header, b"")
        self.assertEqual(a.future.result(3)[0], 0)
        a.due = now()
        a.serve()
        self.assertEqual(a.answer[-1], "busy")
        self.assertEqual(a.tally["direct"], 1)

    def test_reset(self):
        c = Session(self.folder, 256, 0, "common", True)
        try:
            for expected in ("taken", "missing", "late"):
                c.begin("Q", 75)
                c.call("arm", vars(self.t))
                if expected == "late":
                    sleep(.12)
                if expected != "missing":
                    c.call("table", self.header)
                r = c.call("claim", self.claim)
                self.assertEqual((r[0], r[5]), (self.row.expected, expected))
                report, _, _ = c.end()
                self.assertEqual(report.get("vectors", 0), int(expected == "taken"))
        finally:
            summary, _, _ = c.close()
        self.assertEqual(summary, dict(trials=3, tables=2))
