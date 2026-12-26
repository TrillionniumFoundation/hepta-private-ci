import json
import unittest

from .run import HERE, lock
from .simulator import digest


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


class TestResults(unittest.TestCase):
    def test_frozen(self):
        train, held = read("training"), read("results")
        self.assertEqual(read("source"), lock())
        self.assertEqual(train["source"], lock())
        self.assertEqual(held["source"], lock())
        self.assertEqual(held["training"], digest(train))
        self.assertEqual(train["meta"], held["meta"])
        self.assertEqual(train["fingerprints"]["state"], held["fingerprints"]["state"])
        self.assertNotEqual(train["fingerprints"]["paired"], held["fingerprints"]["paired"])
        self.assertEqual(held["receiver"]["received"], 1152)
        for mode in ("shifted", "trained"):
            self.assertEqual(len(train["model"][mode]["numerators"]), 47)
            self.assertGreater(train["model"][mode]["denominator"], 0)

    def test_balance(self):
        for filename, count in (("training", 2268), ("results", 1152)):
            r = read(filename)["summary"]
            self.assertEqual(r["requests"], count)
            m = r["methods"]
            self.assertEqual(m["union"]["cheap"], count-r["no_service"])
            self.assertEqual(m["direct"]["cheap"]+m["transfer"]["cheap"], m["union"]["cheap"]+r["ties"])
            self.assertEqual(m["direct"]["scans"], count)
            for name, ledger in m.items():
                self.assertEqual(ledger["calls"], (1+(name == "union"))*count)
                self.assertEqual(ledger["net_tenths"], 10*ledger["cheap"]-ledger["calls"])
                self.assertGreaterEqual(ledger["feasible"], ledger["cheap"])
                self.assertGreaterEqual(m["union"]["cheap"], ledger["feasible"])
                self.assertGreaterEqual(ledger["scans"], ledger["calls"])
            if filename == "results":
                for split in ("profile", "date", "reverse"):
                    for name in m:
                        for key in ("cheap", "feasible", "calls", "scans", "net_tenths"):
                            self.assertEqual(m[name][key], sum(z["methods"][name][key] for z in r[split].values()))
                for name, contrast in r["paired"]["against"].items():
                    self.assertEqual(contrast["wins"]+contrast["losses"]+contrast["ties"], count)
                    self.assertAlmostEqual(contrast["mean"], (m["trained"]["cheap"]-m[name]["cheap"])/count)

    def test_clocks(self):
        for phase, n in (("train", 2268), ("held", 1152)):
            rows = [read(phase+"_time"+suffix) for suffix in ("", "_repeat")]
            self.assertEqual([x["reverse"] for x in rows], [0, 1])
            for row in rows:
                for method in (("direct", "transfer", "gate") if phase == "held" else ("direct", "transfer")):
                    for clock in ("cpu", "wall"):
                        t = row[method]["end_to_end"][clock]
                        self.assertEqual(t["count"], n)
                        self.assertGreater(t["total_ns"], 0)
                        self.assertGreaterEqual(t["p95_ns"], t["median_ns"])
