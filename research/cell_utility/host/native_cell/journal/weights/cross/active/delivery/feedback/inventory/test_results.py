"""Aggregate-only constraints. Operational timings are not assumed reproducible."""
import json
from pathlib import Path
import unittest

from .audit import ARMS, STAGES


def load(name):
    return json.loads(Path(__file__).with_name(name+".json").read_bytes())


class Costs(unittest.TestCase):
    def test_sum(self):
        record = load("results")
        audit = load("audit")
        self.assertEqual(sum(row["repeated"] for row in audit.values()), 495)
        child = 0
        for domain, r in record["runs"].items():
            for k, item in r["services"].items():
                clipped = audit[domain]["totals"][k]
                self.assertEqual(clipped["all_bytes"], sum(b+c for a, b, c, t in item["legs"].values()))
                self.assertEqual(clipped["all_bytes"]-clipped["probes"], r["prices"]["combined"]["paid"][k])
                self.assertEqual(sum(clipped["stages"][s] for s in STAGES[:2])+item["fixed"],
                                 r["prices"]["distinct"]["paid"][k])
                self.assertEqual(item["learned"], sum(item["stats"].get(s+"_flag0", 0) for s in STAGES))
                child += sum(item["clocks"][role+"_cpu_ns"] for role in ("receiver", "review"))
                self.assertEqual(item["legs"]["retry_receiver"][0], 1)
                self.assertEqual(item["legs"]["probe_duplicate_receiver"][0]+1,
                                 audit[domain]["tasks"]+audit[domain]["repeated"])
        self.assertLessEqual(abs(record["child_cpu_ns"]-child), 100)

    def test_compare(self):
        audit = load("audit")
        for name, r in load("results")["runs"].items():
            z = r["services"]
            self.assertEqual(z["H"]["fixed"]-z["E"]["fixed"], 234)
            self.assertEqual(z["E"]["stats"]["repeat_payload"], z["X"]["stats"]["repeat_payload"])
            self.assertEqual(z["H"]["stats"]["early_payload"], z["S"]["stats"]["early_payload"])
            for label, p in r["prices"].items():
                self.assertEqual(set(ARMS), set(p["capacity"]))
                for k, row in p["versus"].items():
                    self.assertEqual(row["win"]+row["tie"]+row["loss"], row["through"]+1)
                    self.assertEqual(audit[name]["h_over"][label][k]["savings"], p["paid"][k]-p["paid"]["H"])
                    self.assertEqual(row["through"], max(p["paid"][k], p["paid"]["H"]))
