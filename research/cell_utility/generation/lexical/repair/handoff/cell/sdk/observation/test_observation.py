"""No test fixtures or evaluated labels. Synthetic and frozen-train checks only."""
import asyncio
from collections import Counter
from itertools import combinations
import json
import os
from pathlib import Path
import unittest

from .model import (BIND, DETAILS, USAGE, MISSING, MASK, NAMES, NTRAIN, PERMUTATIONS,
                    QUERIES, Student, points, predict, reads, symbols, winners)


class Model(unittest.TestCase):
    def test_all_sets(self):
        from recheck.telecom_limit import points as original
        for m in range(1 << NAMES):
            for n in range(1 << NAMES):
                convert = lambda x: frozenset(i for i in range(NAMES) if x & 1 << i)
                h, f = original(convert(m), convert(n))
                self.assertEqual(points(m, n), (h, f, 3332*h+f))

    def test_ties(self):
        options = tuple(seq for n in range(NAMES+1) for seq in combinations(range(NAMES), n))
        masks = [sum(1 << j for j in seq) for seq in options]
        for labels in ([0, 1, 2, 3, 2, 0], [2, 1], [17, 10], [6, 3, 5], [0, 7, 31]):
            top, mode = winners(tuple(sorted(Counter(labels).items())))
            def score(z):
                return sum(points(y, z)[2] for y in labels)
            self.assertEqual(top, max(masks, key=lambda z: (score(z), labels.count(z))))
            self.assertEqual(mode, max(masks, key=lambda z: (labels.count(z), score(z))))

    def test_table(self):
        sample = [(1, x, x & 1) for x in range(8) for _ in range(2)]
        student = Student(sample)
        self.assertEqual(student.query(1, "C"), "U")
        self.assertEqual(student.query(0, "C"), "none")
        self.assertTrue(student.forecast(0, "U", 1)[1])
        self.assertEqual(student.forecast(1, "C", MISSING)[0], student.forecast(1, "none", 0)[0])
        self.assertTrue(predict([(0, 1)], "U", 1)[1])
        for q in QUERIES:
            self.assertEqual(len(symbols(q)), 1 << MASK[q].bit_count())
            for x in symbols(q):
                self.assertEqual(student.forecast(1, q, x), predict([(a, b) for _, a, b in sample], q, x))
        self.assertEqual(len(student.control(1, 0)), PERMUTATIONS)
        self.assertEqual(student.control(1, 1), Student(sample).control(1, 1))

    def test_lock(self):
        lock = json.loads(Path(__file__).with_name("lock.json").read_text())
        self.assertEqual(lock["calls"]["UD"], 3*NTRAIN)
        self.assertEqual(lock["operations"]["UD"]["queries"], 2*NTRAIN)
        self.assertEqual(lock["unchanged"], NTRAIN)
        self.assertEqual(lock["teachers"], NTRAIN)
        self.assertEqual(sum(lock["selected"].values()), 3)
        self.assertGreaterEqual(lock["loo_utility"]["C"], max(lock["loo_utility"].values()))

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in local SDK")
    def test_permissions(self):
        from host.native_cell.exercise import offline
        from .runner import observe

        async def exercise():
            for q in QUERIES:
                called = []
                def read(op):
                    called.append(op)
                    return {BIND: 0, USAGE: 1, DETAILS: 6}[op] & MASK[q]
                answer, stats = await observe(q, True, read)
                self.assertEqual(called, list(reads(q)))
                self.assertEqual(answer, MASK[q])
                self.assertEqual(stats["approved"], len(called))
                called.clear()
                value, stats = await observe(q, False, read)
                if q != "none":
                    self.assertEqual((value, stats["denied"]), (MISSING, 1))
                self.assertFalse(called)
            for cutoff in (BIND, USAGE, DETAILS):
                trace = []
                def fail_at(op):
                    trace.append(op)
                    return MISSING if cutoff == op else 0
                value, stats = await observe("UD", True, fail_at)
                self.assertEqual(trace[-1], cutoff)
                self.assertEqual((value, stats["unavailable"]), (MISSING, 1))
        with offline():
            asyncio.run(exercise())
