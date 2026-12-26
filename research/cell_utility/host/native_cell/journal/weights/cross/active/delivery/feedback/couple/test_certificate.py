from collections import Counter
from fractions import Fraction as Q
from itertools import combinations, product
import json
from pathlib import Path
import unittest

from ..lot.contract import population
from ..option.audit import TABLE
from ..option.planner import primary
from .verify import EXCLUDE, NINE, TWELVE, arbitrary, dispatch, summarize, verify


class Certificate(unittest.TestCase):
    def test_report(self):
        report = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(verify(), report)
        self.assertEqual(report["all_vectors"], 31680)
        self.assertEqual(report["tied_vectors"], 720)
        self.assertEqual(report["laws"]["twelve"]["all"]["min_win"], 196)
        self.assertEqual(report["laws"]["twelve"]["all"]["max_loss"], 406)
        self.assertEqual(report["laws"]["nine"]["all"]["min_win"], 121)

    def test_all_tied_profiles(self):
        # Reconstruct groups by the observed labels and enumerate all cut
        # counts via Cartesian product, without using the composition helper.
        plans = primary()
        roster, rates = population(plans)
        keys = sorted(rates)
        rows = [[] for _ in keys]
        for (e, h), row in roster.items():
            key = (e, tuple(TABLE[h][x] for x in plans[e].inputs[:3]))
            rows[keys.index(key)].append(row)
        capacity = [sum(x.r == x.w for x in group) for group in rows]
        for law in (NINE, TWELVE):
            hits = Counter(dispatch(law, ticket) for ticket in range(630))
            for i, key in enumerate(keys):
                self.assertEqual(sum(count for m, count in hits.items() if m & (1 << i))*rates[key],
                                 630)
            low = 630
            for exclusions in product(*(range(n+1) for n in capacity)):
                if sum(exclusions) != 8:
                    continue
                vector = []
                for group, drop in zip(rows, exclusions, strict=True):
                    w = [x.w for x in group if x.w < x.r]
                    w += [x.w for x in group if x.w == x.r][drop:]
                    vector.append(sum(w)-sum(x.a for x in group))
                scores = {m: sum(v for i, v in enumerate(vector) if m & (1 << i))
                          for m in hits}
                win = sum(hits[m] for m, gain in scores.items() if gain > 0)
                self.assertEqual(sum(hits[m]*gain for m, gain in scores.items()), 569)
                if exclusions == EXCLUDE:
                    self.assertEqual(win, 196)
                low = min(low, win)
            self.assertEqual(low, 196)

    def test_small_arbitrary(self):
        rows = [[(2, -4), (1, 3)], [(0, -2), (3, 7), (0, 2)], [(1, 4), (0, 1)]]
        arms = ((1, 77), (2, 33), (4, 110), (6, 160), (7, 250))
        flat = [(a, w, i) for i, group in enumerate(rows) for a, w in group]
        for k in range(8):
            all_sets = list(combinations(range(7), k))
            answer = summarize(arms, arbitrary(rows, k), len(all_sets))
            wins, losses, means = [], [], []
            for active in all_sets:
                p = q = d = 0
                for arm, n in arms:
                    diff = sum((w*int(j in active)-a) for j, (a, w, i) in enumerate(flat)
                               if (1 << i) & arm)
                    p += n*int(diff > 0)
                    q += n*int(diff < 0)
                    d += n*diff
                wins.append(p)
                losses.append(q)
                means.append(Q(d, 630))
            self.assertEqual(answer["min_win"], min(wins))
            self.assertEqual(answer["max_loss"], max(losses))
            self.assertEqual(Q(answer["min_diff"]), min(means))
