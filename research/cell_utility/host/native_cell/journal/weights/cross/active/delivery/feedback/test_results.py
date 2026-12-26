"""Aggregate review, including a direct history-partition lower bound."""
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_text())


class Totals(unittest.TestCase):
    def test_independent_partition(self):
        data = read("theory.json")
        inputs = [x for x in range(64) if x.bit_count() in (3, 4, 5)]
        orders = {"main": sorted(inputs, key=lambda x: (17*x+5) % 64),
                  "ascending": inputs, "descending": inputs[::-1]}
        for label, order in orders.items():
            histories = [tuple(b ^ int(sum((x >> i) & 1 for i in mask) in active)
                               for x in order) for mask in combinations(range(6), 3)
                         for b in (0, 1) for active in ((1,), (1, 3), (1, 2, 3))]
            losses = []
            for j in range(len(order)):
                groups = defaultdict(Counter)
                for history in histories:
                    groups[history[:j]][history[j]] += 1
                losses.append(sum(min(c[0], c[1]) for c in groups.values()))
            self.assertEqual(sum(losses), data[label]["vote"]["total"]["errors"])
            self.assertEqual(sum(losses[:10]), data[label]["vote"]["total"]["block_0"])

    def test_costs(self):
        for panel, roles in read("theory.json").items():
            for name, record in roles.items():
                old = record["total"]
                self.assertEqual(old["tasks"], 41*old["worlds"])
                self.assertEqual(old["reads"], old["service_reads"]+old["teacher_reads"])
                self.assertEqual(old["service_reads"], old["errors"]+old["tasks"])
                self.assertEqual(old["errors"], sum(old["block_"+str(i)] for i in range(4)))
                c = record["influence"]
                if c:
                    self.assertEqual(panel, "main")
                    self.assertEqual(c["net"], c["gains"]-c["losses"])
                    self.assertEqual(c["positive"]+c["zero"]+c["negative"], old["tasks"])
                    self.assertGreaterEqual(c["zero"], old["worlds"])
                    if name != "prior_step":
                        base = "prior" if name == "prior_vote" else "fixed"
                        self.assertEqual(c["frozen_minus_online"],
                                         roles[base]["total"]["errors"]-old["errors"])

    def test_service(self):
        truth = read("theory.json")["replica"]
        runs = read("results.json")["runs"]
        self.assertEqual(set(runs), set(truth))
        for name, row in runs.items():
            total = row["total"]
            self.assertEqual(total, truth[name]["total"])
            online = name not in ("prior", "fixed")
            count = total["tasks"] if online else total["worlds"]
            self.assertEqual(row["native"]["loads"], count)
            self.assertEqual(row["native"]["query_n"], 984)
            self.assertEqual(row["native"]["weights"], 986*count)
            self.assertEqual(row["feedback"].get("feedback_n", 0),
                             total["demos"]+online*total["tasks"])
            if online:
                self.assertEqual(row["service"]["invalidated"], 984)
                withdrawal = row["withdrawal"]
                for field in ("blocked", "before_n", "rebuilt", "repeats_blocked"):
                    self.assertEqual(withdrawal[field], 24)
                self.assertEqual(withdrawal["after_n"], 984)
                self.assertEqual(withdrawal["loads"], 48)
            else:
                self.assertNotIn("withdrawal", row)


if __name__ == "__main__":
    unittest.main()
