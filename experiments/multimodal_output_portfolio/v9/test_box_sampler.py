"""Ticket coverage, causal execution and exact box replay for 12 tables."""

import collections
import itertools
import json
import math
import unittest
from fractions import Fraction as F
from pathlib import Path

from box_sampler import Table, compile_tables
from test_law_control import P, M, enumerate_exact, mask_for, work
from test_robust_box import verify


class SamplerTest(unittest.TestCase):
    def test_finite_tickets(self):
        saved = json.loads(Path(__file__).with_name("box_sampler_results.json").read_text())
        reference = json.loads(Path(__file__).with_name("robust_box_results.json").read_text())
        self.assertEqual(len(saved), 12)
        for drop in (2, 5, 10, 15):
            worlds = []
            for a in itertools.product(*[(a, a-drop) for a in (88, 91, 86, 89)]):
                rows, q = enumerate_exact(True, a)
                worlds.append(rows)
            lb, _ = verify(reference[f"{drop}/adaptive"]["0.03"], worlds, q)
            for bits in (8, 16, 32):
                rec = saved[f"{drop}/{bits}"]
                table = Table(rec)
                self.assertEqual(bits, table.bits)
                counts = [end - begin for begin, end in zip((0,) + table.ends[:-1],
                                                            table.ends, strict=True)]
                if bits <= 16:
                    freq = collections.Counter(table.choose(i) for i in range(1 << bits))
                    self.assertEqual([freq[p] for p in table.policies], counts)
                begin = 0
                for end, p in zip(table.ends, table.policies, strict=True):
                    self.assertEqual(table.choose(begin), p)
                    self.assertEqual(table.choose(end - 1), p)
                    for r in range(16):
                        calls, draws = [], []

                        def read(j):
                            calls.append(j)
                            return r >> j & 1

                        def getbits(k):
                            draws.append(k)
                            return begin

                        y, c = table.execute(getbits, read)
                        mask = mask_for(p, r)
                        self.assertEqual(draws, [bits])
                        self.assertEqual(len(calls), len(set(calls)))
                        self.assertEqual(sum(1 << j for j in calls), mask)
                        self.assertEqual((y, c), (r & mask, work(mask)))
                    begin = end
                # Ticket and world probabilities combine as exact integers.
                hmax = mmax = F(0)
                for rows in worlds:
                    v = [sum(F(n, 1 << bits) * rows[p][j]
                             for n, p in zip(counts, table.policies, strict=True))
                         for j in range(17)]
                    h = sum((x - q0) ** 2 for x, q0 in zip(v[1:], q, strict=True)) / P**2
                    hmax, mmax = max(hmax, h), max(mmax, v[0] / M)
                self.assertLessEqual(hmax, F(".03"))
                self.assertEqual(float(hmax), rec["worst_h"])
                self.assertEqual(float(mmax), rec["worst_moment"])
                self.assertGreaterEqual(mmax, lb)
                gap = math.log(float(mmax / lb)) / (40 * math.log1p(.03))
                self.assertLess(gap, {8: 2.e-4, 16: 5.e-7, 32: 1.e-7}[bits])
            enumerate_exact.cache_clear()
        self.assertEqual(json.loads(json.dumps(compile_tables())), saved)

    def test_invalid(self):
        for bad in ([0, [], [0, [], []]], [4, [], []], [1, [], [3, [2, [], []], []]]):
            with self.assertRaises(ValueError):
                Table(dict(bits=8, pieces=[(bad, 256)]))
        with self.assertRaises(ValueError):
            Table(dict(bits=8, pieces=[([], 255)]))
        table = Table(dict(bits=8, pieces=[([0, [], []], 256)]))
        for ticket in (-1, 256, False, .25):
            with self.assertRaises(ValueError):
                table.choose(ticket)
        with self.assertRaises(ValueError):
            table.execute(lambda k: 1, lambda j: 2)


if __name__ == "__main__":
    unittest.main()
