"""Price closure, grammar witnesses, and original authorization invariants."""
import json
from pathlib import Path
import unittest

from .rank import grammar
from .audit import cardinality, ARMS


def read(stem):
    return json.loads(Path(__file__).with_name(stem+".json").read_bytes())


class Measurements(unittest.TestCase):
    def test_cardinality(self):
        for m in (1, 2, 14, 15):
            n, state = 90, grammar(m)[0]
            independent = cardinality(n, m)
            self.assertEqual(independent, [state(k, 0, 0) for k in range(n+1)])
            self.assertTrue(all(x <= (1+2*m)**i for i, x in enumerate(independent)))

    def test_full(self):
        result, reports = read("results"), read("audit")
        for d, data in result["runs"].items():
            for mode, group in data["cases"].items():
                self.assertEqual(set(group["routes"]), set(ARMS))
                for k, row in group["routes"].items():
                    distinct, repeat, left, short = reports[d][mode][k]
                    self.assertEqual(left+row["used"], 16384)
                    self.assertEqual(short, row["short"])
                    self.assertEqual(distinct+repeat, row["wire"]["C"][0])
                    self.assertEqual(row["wire"]["V"][0], row["wire"]["C"][0])
                    self.assertEqual(row["wire"]["T"][0], 4 if k in "SHX" else 2)
                    self.assertEqual(row["wire"]["R"][0], 1)
                    self.assertEqual(row["used"], sum(b+c for _, b, c in row["wire"].values()))
                    fee = data["paired"][k]["charged"]
                    self.assertLessEqual(fee["J"], fee["U"])

    def test_repeat_controls(self):
        old = json.loads((Path(__file__).resolve().parent.parent/"capacity"/"results.json").read_bytes())
        for domain, data in read("results")["runs"].items():
            for k, repeat in data["cases"]["C"]["routes"].items():
                original = old["runs"][domain]["cases"]["C16384"]["routes"][k]
                self.assertEqual({a: b for a, b in repeat.items() if a != "ns"},
                                 {a: b for a, b in original.items() if a != "ns"})
