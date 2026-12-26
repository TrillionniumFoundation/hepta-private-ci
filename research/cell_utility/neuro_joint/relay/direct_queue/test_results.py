import json,unittest
from fractions import Fraction as F
from .run import HERE,DOMAINS,root,lock
from .replay import ZERO,OFFSETS
from .state import IDS
from ..direct_repeated.study import TEACHERS


def read(name):
    return json.loads((HERE/name).read_bytes())


class TestResults(unittest.TestCase):
    def setUp(self):
        self.record = read("decisions.json")
        self.results = read("results.json")

    def test_conservation(self):
        self.assertEqual(self.record["source"],lock())
        self.assertEqual(self.results["source"],lock())
        self.assertEqual(self.results["prior"],root(self.record))
        self.assertEqual(sum(x["naive"] for x in self.record["dates"].values()),1968)
        for d in DOMAINS:
            for name,row in self.record["roster"][d]["main"].items():
                self.assertEqual(row["issued"],sum(row[k] for k in ("consumed","late","missing","not_solicited")))
                self.assertEqual(row["consumed"],sum(row[k].get("reported",0) for k in ("train","held")))
                self.assertEqual(row["consumed"],sum(row[k].get("new",0) for k in ("train","held")))
                self.assertEqual(row["request_bytes"],2*row["issued"])
                self.assertEqual(row["visible_bytes"],2*row["consumed"])
                self.assertEqual(row["late_bytes"],2*row["late"])
                self.assertEqual(row["extra_key_each"],32*row["issued"] if "/keyed/" in name else 0)
                self.assertEqual(row["held"]["calls"],sum(row["held"].get("chosen_"+t,0) for t in TEACHERS))
                if name.startswith("warm/"):
                    self.assertEqual(row["train"].get("calls",0),0)

    def test_costs_and_shifts(self):
        held = self.results["held"]
        self.assertEqual(self.results["ordering"],[list(v) for v in OFFSETS])
        for domain,panel in held.items():
            table = panel["counts"]
            self.assertEqual(table["leader"]["switches"],0)
            for k,row in table.items():
                self.assertEqual(F(row["net"]),row["solved"]-F(row["switches"],10))
                if domain=="pooled":
                    self.assertEqual(row["calls"],220)
                    for field in ("calls","solved","nominal_fourth","last","wait_us","service_us","net"):
                        self.assertEqual(F(row[field]),sum(F(held[d]["counts"][k][field]) for d in DOMAINS))
            for name,item in panel["shifts"].items():
                for h in (-1,0,1):
                    j = OFFSETS.index((h,h,h))
                    self.assertEqual(item["raw_cases"][j],table[name]["solved"])
                    self.assertEqual(F(item["net_cases"][j]),F(table[name]["net"]))
            for mode in ("global","keyed"):
                self.assertEqual(table[f"cold/{mode}/None"],table["gpt"])
                self.assertEqual(table[f"warm/{mode}/None"],table["leader"])

    def test_clocks(self):
        for label in ("clock.json","clock_repeat.json"):
            for mode in ("global","keyed"):
                clock = read(label)[mode]
                self.assertLess(clock["max_abs"],1e-12)
                self.assertEqual(clock["calls"],656)
                self.assertEqual(clock["updates"],sum(self.record["roster"][d]["main"][f"cold/{mode}/0"]["consumed"]
                                                      for d in DOMAINS))
                for timing in clock["timing"].values():
                    self.assertEqual(len(timing["pairs"]),7)
                    self.assertGreater(timing["cpu_ns"],0)


if __name__=="__main__":
    unittest.main()
