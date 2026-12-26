"""Independently reconcile transport counts, checks and per-environment deltas."""
from collections import Counter
import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent
MODES = ("row", "join")
ARMS = ("ordinary", "reserve")
STAGES = ("execution", "final", "withdrawal", "shutdown")


def read(path="results.json"):
    return json.loads((HERE/path).read_text())


def counts(bag):
    if isinstance(bag, int):
        return bag
    return {k: counts(v) for k, v in bag.items() if k != "ns" and not k.endswith("_ns")}


def totals(result):
    costs = Counter(wall=result["wall_ns"])
    for arm in ARMS:
        r = result[arm]
        service = r["service"]
        costs.update(calls=r["valid"]["transactions"]["ns"], service=service["paired_ns"],
                     sdk=service["sdk_ns"], teaching=service["lesson_ns"],
                     verify=sum(v["ns"] for k, v in r["valid"].items() if k != "transactions"))
    return costs


class Audit(unittest.TestCase):
    def test_equal_work(self):
        previous = read("../rebind/results.json")["scores"]
        for key, methods in read()["scores"].items():
            self.assertEqual(counts(methods["row"]), counts(methods["join"]))
            for arm in ARMS:
                row, old = methods["join"][arm], previous[key][arm]
                for part in ("service", "checks", "feedback"):
                    self.assertEqual(counts(row[part]), counts(old[part]))
                gate = Counter()
                for part in STAGES:
                    self.assertEqual(counts(row[part].get("bind", {})),
                                     counts(old[part].get("bind", {})))
                    gate.update(row[part].get("host", {}).get("approval", {}))
                # Also count one post-service check per skipped observation.
                service = row["service"]
                expected = (2*(gate["read"]+gate["bind"])+gate["retire"]
                            + service["tasks"]-service["confirmed"])
                self.assertEqual(row["valid"]["transactions"]["n"], expected)

    def test_pairs(self):
        result = read()
        for key, orders in result["pairs"].items():
            a, b = [totals(result["scores"][key][m]) for m in MODES]
            for k in a:
                all_pairs = orders["all"][k]
                self.assertEqual(all_pairs["row_minus_join_ns"], a[k]-b[k])
                self.assertEqual(all_pairs["count"], 24)
                for field in ("count", "positive", "row_minus_join_ns"):
                    self.assertEqual(all_pairs[field], orders["row_first"][k][field]+
                                     orders["join_first"][k][field])
                self.assertLessEqual(all_pairs["min_ns"], all_pairs["median_ns"])
                self.assertLessEqual(all_pairs["median_ns"], all_pairs["max_ns"])


if __name__ == "__main__":
    unittest.main()
