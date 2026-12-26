import asyncio
from collections import defaultdict
from itertools import product
import os
from pathlib import Path
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from host.native_cell.owner import expected
from ..drift.panel import TEACHERS
from ..insertion.model import payload
from .policy import ARMS, Moments, Report, choose, values
from .run import experiment


def prepare(records):
    moments = Moments()
    for windows in records:
        moments.absorb(windows)
    masks = choose(expected(moments.counts), moments.counts, moments.multi, moments.bills)
    return moments, masks


class Policies(unittest.TestCase):
    def test_opposite_alignments(self):
        a, b, c, d = (), (2, 2), (1, 2, 1), (2,)
        first, x = prepare(((a, b), (c, d)))
        second, y = prepare(((a, c), (b, d)))
        self.assertEqual((first.counts, first.multi, x["I"], x["B"]),
                         (second.counts, second.multi, y["I"], y["B"]))
        self.assertEqual([v[:2] for v in first.metrics()], [v[:2] for v in second.metrics()])
        for bundles, expected_totals in ((((a, b), (c, d)), first), (((a, c), (b, d)), second)):
            measured = [sum(len(payload(record, values(m))[0]) for record in bundles) for m in range(32)]
            self.assertEqual(measured, expected_totals.bills)
        selected = lambda z: {i for i in range(32) if z[i] == min(z)}
        self.assertEqual(selected(first.bills), {17, 19})
        self.assertEqual(selected(second.bills), {0, 1, 2, 3})
        self.assertNotEqual(x["O"], y["O"])

    def test_masks(self):
        for n in range(7):
            records = [(w, (1,), ()) for w in product((1, 2), repeat=n)]
            table, masks = prepare(records)
            self.assertEqual(masks["P"], 11)
            self.assertEqual(masks["D"], 9)
            for m in range(32):
                expected_B = sum(len(payload(record, values(m))[0]) for record in records)
                self.assertEqual(expected_B, table.bills[m])

    def test_parallel_conflict(self):
        _, masks = prepare((((2,), (2,), ()),))
        self.assertEqual(masks["B"] & 1, 1)
        self.assertEqual(masks["I"] & 1, 0)


@unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "native executable")
class SDK(unittest.TestCase):
    def test_pipeline(self):
        gettempdir()
        worker = Path(os.environ["HEPTA_CELL_BIN"])
        calls = []
        def source(fit):
            calls.append(fit)
            data = {t: {(0, j): ((), (2, 1), (1,)*j) for j in ((0,) if fit else (1, 2, 3))}
                    for t in TEACHERS}
            return data, {t: dict(tasks=1) for t in TEACHERS}
        groups = defaultdict(Report)
        with offline():
            result = asyncio.run(experiment("airline", worker, source, groups))
        self.assertEqual(calls, [True, False])
        self.assertEqual(result["sender"]["Learn_processes"], 9)
        self.assertEqual(result["receiver"]["deliveries"], 9*len(ARMS))
        self.assertEqual(groups["all"].summary["trials"], 9)
        for arm in ARMS:
            self.assertEqual(result["ipc"]["denied/"+arm]["n"], 1)
            self.assertEqual(result["ipc"]["revoked/"+arm]["n"], 1)
