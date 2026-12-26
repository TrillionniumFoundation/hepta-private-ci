"""Aggregate checks without using the deployment's action or masking routines."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import unittest

BASE = Path(__file__).parent


def read(name):
    return json.loads((BASE/name).read_text())


def vectors():
    for group in combinations(range(6), 3):
        values = [sum((x >> i) & 1 for i in group) for x in range(64)]
        for op in ((0, 1, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1)):
            for y in (0, 1):
                yield [op[v] ^ y for v in values]


class Audit(unittest.TestCase):
    def test_independent_costs(self):
        table = list(vectors())
        inputs = [x for x in range(64) if 3 <= x.bit_count() <= 5]
        entries = read("theory.json")
        data = read("results.json")
        self.assertEqual(data["selected"], entries["selected"])

        def savings(z, x):
            groups = [[row[x] for row in table if row[z] == y] for y in (0, 1)]
            return sum(max(0, 2*sum(out)-len(out)) for out in groups)

        def price(z):
            all_gains = [savings(z, x) for x in inputs]
            return -sum(all_gains), sum(x > 0 for x in all_gains), z

        selected = min(price(z) for z in range(64) if z not in inputs)[2]
        self.assertEqual(data["selected"], selected)
        for key, z in (("spontaneous", 7), ("prior", selected)):
            targets = [x for x in inputs if x != z]
            gains = sorted((savings(z, x) for x in targets), reverse=True)
            curve = entries[key]["curve"]
            for k, position in enumerate(curve):
                self.assertEqual(position["saved"], sum(gains[:k]))
                self.assertEqual(position["queries"], sum(g > 0 for g in gains[:k]))
                self.assertEqual(position["high"]+position["low"], position["saved"])
            checks = data["pairs"]["cold_minus_"+key]
            self.assertEqual(checks["help"], curve[-1]["high"])
            self.assertEqual(checks["harm"], -curve[-1]["low"])
            self.assertEqual(checks["saved"], curve[-1]["saved"])
            totals = Counter()
            for row in table:
                improvement = 0
                for x in targets:
                    possible = [other[x] for other in table if other[z] == row[z]]
                    choice = 2*sum(possible) > len(possible)
                    improvement += row[x]-int(row[x] != choice)
                totals[str(improvement)] += 1
            self.assertEqual(checks["gains"], dict(totals))

    def test_price_extension(self):
        table = list(vectors())
        inputs = [x for x in range(64) if 3 <= x.bit_count() <= 5]

        def read_values(z):
            answer_groups = [[row for row in table if row[z] == y] for y in (0, 1)]
            values = []
            for x in inputs:
                if z == x:
                    continue
                saved, polls = 0, 0
                for group in answer_groups:
                    act = 2*sum(row[x] for row in group) > len(group)
                    for row in group:
                        saved += row[x]-int(row[x] != act)
                        polls += 4+int(row[x] != act)
                if saved:
                    self.assertEqual(polls, 540-saved)
                values.append(saved)
            return sorted(values, reverse=True)

        first = read_values(7)
        self.assertEqual(Counter(first), {24: 6, 20: 19, 16: 3, 12: 12})
        prior = read_values(63)
        self.assertEqual(Counter(prior), {40: 6, 28: 15, 20: 20})
        for z in range(63):
            if z not in inputs:
                self.assertLessEqual(max(read_values(z)), min(prior))
        for cap in range(42):
            self.assertEqual(sum(prior[:cap])-180 > sum(first[:cap]), cap >= 17)
        costs = read("results.json")["arms"]
        for key, values in (("prior", prior), ("spontaneous", first)):
            self.assertEqual(costs[key]["approvals"]["queries"], sum(540-g for g in values))

    def test_with_lesson(self):
        table = list(vectors())
        inputs = [x for x in range(64) if 3 <= x.bit_count() <= 5]
        data = read("results.json")
        before, cold, after, price = Counter(), Counter(), Counter(), Counter()

        def service(row, query):
            same = [item for item in table if item[query] == row[query]]
            total = 0
            for x in inputs:
                d = x != query and 2*sum(item[x] for item in same) > len(same)
                total += 1+int(d != row[x])
            return total

        for world in table:
            extra = 1+world[63]
            prior, natural = service(world, 63), service(world, 7)
            cold_reads = sum(1+world[x] for x in inputs)
            price[world[7]] += extra
            before[str(natural-prior)] += 1
            cold[cold_reads-prior-extra] += 1
            after[natural-prior-extra] += 1
        self.assertEqual(dict(before), data["pairs"]["spontaneous_minus_prior"]["gains"])
        self.assertEqual(sum(price.values()), data["arms"]["prior"]["teaching"]["reads"])
        self.assertEqual(dict(price), {0: 80, 1: 100})
        self.assertEqual(dict(cold), {-5: 20, -1: 60, 15: 20, 37: 20})
        self.assertEqual(dict(after), {-6: 10, -4: 10, -2: 40, 0: 40,
                                       14: 9, 16: 9, 36: 1, 38: 1})

    def test_approvals(self):
        math = read("theory.json")
        rows = read("results.json")["arms"]
        for key, data in rows.items():
            s = data["service"]
            self.assertEqual(s["tasks"], 120*41)
            self.assertEqual(s["reads"], s["tasks"]+s["errors"])
            if key == "cold":
                self.assertEqual(s["errors"], 120*41//2)
                self.assertFalse(data["approvals"])
                continue
            self.assertEqual(data["feedback"]["feedback_n"], 120)
            self.assertEqual(data["teaching"]["reads"], 180)
            self.assertEqual(s["initial"], 120*math[key]["questions"])
            self.assertEqual(s["reads"], rows["cold"]["service"]["reads"]-
                             math[key]["totals"]["saved"])
            checks = 3*s["initial"]+s["covered_reads"]
            counts = data["approvals"]
            self.assertEqual((counts["queries"], counts["sent"], counts["received"]),
                             (checks, checks, checks))
            self.assertEqual(data["review"]["denied"], s["initial"])
            self.assertEqual(data["execution"]["bind"]["predict"]["n"], s["initial"])
            self.assertEqual(data["withdrawal"]["checks"]["withheld"], 120)
            self.assertEqual((data["checks"]["source"], data["checks"]["consumer"]), (60, 60))


if __name__ == "__main__":
    unittest.main()
