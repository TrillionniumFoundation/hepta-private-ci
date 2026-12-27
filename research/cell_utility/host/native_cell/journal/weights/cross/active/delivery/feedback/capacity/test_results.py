"""Aggregate operational assertions, independent of machine timing."""
import json
from pathlib import Path
import unittest

from .audit import ARMS, CASES, STAGES


def read(name):
    return json.loads(Path(__file__).with_name(name+".json").read_bytes())


class Measurements(unittest.TestCase):
    def test_clipping(self):
        result, audit = read("results"), read("audit")
        child = 0
        for d, domain in result["runs"].items():
            self.assertEqual(set(domain["cases"]), CASES)
            for key, service in domain["cases"].items():
                budget = int(key[1:].rstrip("R"))
                self.assertEqual(set(service["routes"]), set(ARMS))
                for arm, row in service["routes"].items():
                    primary, repeat, left, short = audit[d][key][arm]
                    n = primary+repeat
                    wire = row["wire"]
                    self.assertEqual(row["short"], short)
                    self.assertGreaterEqual(left, 0)
                    self.assertEqual(row["used"]+left, budget)
                    self.assertEqual(row["used"], sum(x+y for _, x, y in wire.values()))
                    self.assertEqual(primary, sum(row["stages"].get(k, 0) for k in STAGES[:2]))
                    self.assertEqual(n, sum(row["stages"].values()))
                    for tag in "DCV":
                        self.assertEqual(wire[tag][0], n)
                    self.assertEqual(wire["T"][0], 4 if arm in "SHX" else 2)
                    self.assertEqual(wire["R"][0], n if key.endswith("R") else 1)
                    self.assertEqual(wire["D"][1], row["stats"]["request_bytes"]+5*n)
                    self.assertEqual(wire["D"][2], row["stats"]["order_bytes"]+4*n)
                    if short:
                        self.assertGreater(row["ns"]["failed_quote"], 0)
                    child += row["ns"]["receiver"]+row["ns"]["review"]
        self.assertLessEqual(abs(result["children_ns"]-child), 500)

    def test_same_fee(self):
        for d, domain in read("results")["runs"].items():
            for key, case in domain["cases"].items():
                r = case["routes"]
                for arm in ARMS:
                    self.assertEqual(r[arm]["fixed"]-r["T"]["fixed"], 254 if arm in "SHX" else 0)
                if key.startswith("C"):
                    self.assertEqual(r["U"]["wire"]["I"], r["H"]["wire"]["I"])
            for arm in ARMS:
                paired = domain["paired"][arm]
                counts = [sum(domain["cases"][k]["routes"][arm]["stages"].values())
                          for k in ("C16384", "F16384")]
                self.assertEqual(paired[0], min(counts))
