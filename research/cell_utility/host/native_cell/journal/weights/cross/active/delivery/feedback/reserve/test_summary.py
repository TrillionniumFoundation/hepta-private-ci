"""Review aggregate deletions, eligibility and delivered costs."""
import json
from pathlib import Path
import unittest

from ....tree import answer
from ..policy import MAIN, WORLDS
from ..theory import demos
from .theory import route

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_text())


class Results(unittest.TestCase):
    def test_distance_counts(self):
        # Independent of the two-register update: count direct Hamming
        # disagreements to the full observed label history for each candidate.
        data = read("theory.json")["streams"]
        for flow in ("fixed", "adaptive"):
            for start in ("cold", "prior"):
                result = data[flow][start]
                totals = [0, 0]
                for world in WORLDS:
                    initial = demos(world) if start == "prior" else []
                    costs = {h: 0 for h in WORLDS if all(answer(h, x) == y for x, y in initial)}
                    path = route(world, initial, flow == "adaptive")[0]
                    for x in path:
                        actual = answer(world, x)
                        first = min((d for h, d in costs.items() if answer(h, x) != actual),
                                    default=42)
                        totals[0] += int(first == 0)
                        totals[1] += int(first <= 1)
                        for candidate in costs:
                            costs[candidate] += int(answer(candidate, x) != actual)
                for key, count in zip(("ordinary", "reserve"), totals):
                    row = result[key]
                    self.assertEqual(row["all"]["stored"], count)
                    self.assertEqual(row["all"]["cases"], 120*sum(range(1, 42)))
                    self.assertEqual(row["last"]["cases"], 120*41)
                    if key == "reserve":
                        for sample in ("all", "last"):
                            self.assertEqual(row[sample].get("wider", 0), 0)
                stats = result["routing"]
                self.assertEqual(stats["more"]-stats["less"],
                                 stats["fresh_errors"]-stats["shadow_errors"])

    def test_routing_example(self):
        self.assertEqual((MAIN[0], MAIN[1], MAIN[2], MAIN[-1]), (11, 60, 45, 26))
        given = [h for h in WORLDS if answer(h, 11)]
        self.assertEqual((len(given), sum(answer(h, 60) for h in given)), (60, 36))

    def test_sdk(self):
        old = read("../select/results.json")["pairs"]
        current = read("results.json")["pairs"]
        for start, data in current.items():
            reference = old[start]["runs"]["select"]
            rows = data["runs"]
            eligibility = data["comparison"]["eligible"]
            for kind, run in rows.items():
                actual = run["service"]
                self.assertEqual(actual["tasks"], 984)
                self.assertEqual(actual["reads"], reference["service"]["reads"])
                self.assertEqual(actual["updates"], reference["service"]["applications"])
                self.assertEqual(actual["recorded"], actual["updates"]+actual["spare"])
                self.assertEqual(run["feedback"]["feedback_n"],
                                 run["teaching"]["demos"]+actual["recorded"])
                self.assertEqual(run["native"]["weights"], run["native"]["loads"]*986)
                self.assertEqual(run["native"]["query_n"], 984)
                audit = run["withdrawal"]
                self.assertEqual(audit["duplicates_blocked"], eligibility)
                self.assertEqual(audit["blocked"], eligibility)
                self.assertEqual(audit["after_n"], eligibility*41)
                if kind == "ordinary":
                    self.assertEqual(actual["spare"], 0)


if __name__ == "__main__":
    unittest.main()
