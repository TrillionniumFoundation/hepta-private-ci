"""Independent exact enumeration of excluded ties using direct ballot counts."""
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations
from math import comb
import json
from pathlib import Path
import unittest

from ..waitoffer.robust import groups
from .extrema import analyze, limits


def enumerate_exclusions():
    # Obtain each rate by testing all possible slope changes, without using
    # the production threshold, availability mask, grouping table or tie DP.
    values = []
    for group in groups():
        paid = sum(a for a, _ in group)
        positive = sorted({w for _, w in group if w > 0})
        candidates = [r for r in positive if sum(w for _, w in group if w < r) <= paid
                      <= sum(w for _, w in group if w <= r)]
        if not candidates:
            raise ValueError("no valid rate")
        # For a flat interval take the upper breakpoint.
        r = max(candidates)
        values.extend((a, w, r) for a, w in group)
    masks = Counter(tuple(t*r < 630 for _, _, r in values) for t in range(630))
    boundary = sorted((Q(w, r) for _, w, r in values), reverse=True)[10]
    if boundary != 1 or len(masks) != 6:
        raise ValueError("unexpected condition")
    # Start with all ties accepted, remove any eight of them. Six independent
    # octets encode the losses on each of the six bands. No carry is possible.
    initial = [sum(a if not take else w*int(w <= r)
                   for take, (a, w, r) in zip(mask, values, strict=True)) for mask in masks]
    tied = [i for i, (_, w, r) in enumerate(values) if w == r]
    excluded = sum(w > r for _, w, r in values)
    k = 80-69-excluded
    if not (k == 8 and k*max(values[i][1] for i in tied) < 256):
        raise ValueError("packing outside bounds")
    ballots = [sum((values[i][1]*int(mask[i])) << (8*j) for j, mask in enumerate(masks))
               for i in tied]
    histogram = Counter(map(sum, combinations(ballots, k)))
    totals = Counter()
    averages = set()
    for packed, n in histogram.items():
        probabilities = Counter()
        mean = 0
        for j, size in enumerate(masks.values()):
            score = initial[j]-((packed >> (8*j)) & 255)
            probabilities[(score > 88)-(score < 88)] += size
            mean += size*score
        totals[tuple(Q(probabilities[x], 630) for x in (1, 0, -1))] += n
        averages.add(Q(mean, 630))
    return len(histogram), totals, averages


class Exclusions(unittest.TestCase):
    def test_all_worst_assignments(self):
        facts = json.loads(Path(__file__).with_name("ties.json").read_text())
        distinct, direct, means = enumerate_exclusions()
        self.assertEqual(sum(direct.values()), comb(26, 8))
        self.assertEqual(distinct, facts["profiles"])
        self.assertEqual(means, {Q(facts["mean"])})
        observed = {(Q(i["better"]), Q(i["equal"]), Q(i["worse"])): i["masks"]
                    for i in facts["probabilities"]}
        self.assertEqual(direct, observed)

    def test_all_count_vectors(self):
        rows = json.loads(Path(__file__).with_name("extrema.json").read_text())
        self.assertEqual(analyze(), rows)
        for row in rows:
            self.assertEqual(row["masks"], comb(80, row["active"]))
        self.assertEqual(next(r["active"] for r in rows if r["loss_high"] == "0"), 77)
        self.assertEqual(next(r["active"] for r in rows if r["win_low"] == "1"), 78)

    def test_toy_masks(self):
        rows = ((1, 1, 3), (1, 0, -2), (2, 1, -1), (2, 2, 4), (7, 0, 3), (10, -1, 4))
        paid = sum(a for _, a, _ in rows)
        for n in range(7):
            expected = limits(rows, n)
            wins, losses = [], []
            for active in combinations(range(6), n):
                values = [sum((w if i in active else 0) if ticket*r < 630 else a
                              for i, (r, a, w) in enumerate(rows)) for ticket in range(630)]
                wins.append(Q(sum(x > paid for x in values), 630))
                losses.append(Q(sum(x < paid for x in values), 630))
            for tag, actual in (("win", wins), ("loss", losses)):
                self.assertEqual(Q(expected[tag+"_low"]), min(actual))
                self.assertEqual(Q(expected[tag+"_high"]), max(actual))
