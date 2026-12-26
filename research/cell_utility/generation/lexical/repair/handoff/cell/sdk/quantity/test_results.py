"""Recompute panels, approval and wire budgets using only released aggregate results."""
from collections import Counter
import json
from pathlib import Path
import unittest

from .arithmetic import ORDER, LIMITS, WANTED, summary

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE/name).read_text())


class Published(unittest.TestCase):
    def setUp(self):
        self.data = load("results.json")
        self.train = load("lock.json")

    def test_training_and_coverage(self):
        lock = self.train
        self.assertEqual(lock["training"], 74)
        self.assertEqual(lock["selected"], 15)
        self.assertEqual(lock["amounts"], {"1": 15, "2": 15})
        self.assertEqual(lock["table"], dict(local=1, budget=[0, 1, 2], answer=[0, 1, 2]))
        demo = lock["demonstrations"]
        self.assertEqual(demo["applied"], demo["tasks"])
        self.assertEqual(demo["approved"], demo["entered"])
        self.assertEqual(demo["amounts"], sum(lock["amounts"].values()))
        self.assertEqual(demo["entered"], 506)
        self.assertEqual(self.data["screened"], 64)
        self.assertEqual(self.data["screen"]["entered"], 128)
        self.assertEqual(self.data["eligible"], 32)
        self.assertEqual(self.data["screening_wire"], dict(sent=321, received=130))
        self.assertEqual(self.data["sent"], 321+sum(r["sent"] for r in self.data["wire"].values()))
        self.assertEqual(self.data["received"], 130+sum(r["received"] for r in self.data["wire"].values()))

    def test_every_method(self):
        cases = self.data["scores"]
        self.assertEqual(set(cases), set(ORDER)|{"missing", "refuses"})
        n = self.data["eligible"]
        for method, fees in self.data["sdk"].items():
            primary, total = Counter(), Counter()
            for key, rows in cases.items():
                row = rows[method]
                total.update(row)
                if key in ORDER:
                    primary.update(row)
                    self.assertEqual(row["hit"], row["applied"])
                    self.assertEqual(row["units"], WANTED[ORDER.index(key)]*row["applied"])
                else:
                    self.assertEqual(row["applied"], 0)
                    self.assertEqual(row["completed"], 0)
                    if key == "missing":
                        self.assertEqual(row["quotes"], 0)
                        self.assertEqual(row["missing"], n)
                    else:
                        self.assertEqual(row["quotes"], row["refusals"])
                self.assertEqual(row["tasks"], n)
                self.assertEqual(row["drift"], 0)
                self.assertEqual(row["before"], n if method not in ("answer", "copy") else 0)
                self.assertEqual(sum(row[k] for k in ("hit", "empty", "wrong", "blocked_missing")), n)
                self.assertEqual(row["quotes"], row["hit"])
                self.assertEqual(row["quotes"], row["refusals"]+row["applied"])
                self.assertLessEqual(row["completed"], row["excellent"])
            self.assertEqual(dict(primary), self.data["primary"][method])
            combined = Counter(fees)
            for field in ("applied", "entered", "refusals", "tasks"):
                self.assertEqual(combined[field], total[field])
            steps = ("identity", "location", "line", "roaming", "limits", "amounts", "prices",
                     "confirmations", "applied", "devices", "diagnostics", "reports")
            self.assertEqual(sum(combined[f] for f in steps), combined["entered"])
            self.assertEqual(combined["prices"], total["quotes"])
            self.assertEqual(combined["confirmations"], total["quotes"])
            self.assertEqual(combined["limits"], 7*n if method in ("budget", "ceiling") else 0)
            for field in ("amounts", "reports", "proposals", "permissions", "tasks"):
                self.assertEqual(combined[field], 7*n)
            k = total["entered"]
            self.assertEqual(combined["approved"], k)
            self.assertEqual(combined["interruptions"], k)
            self.assertEqual(combined["model_calls"], k+7*n)
            self.assertEqual(self.data["wire"][method], dict(sent=k+6*7*n, received=k+3*7*n))

    def test_counterfactuals(self):
        derived = summary()
        self.assertEqual(derived, load("arithmetic.json"))
        self.assertEqual(derived["bounds"], dict(unconditioned=96, budget=96, budget_or_reject=64, answer=160))
        self.assertEqual(derived["coverage"]["1"]["both"], 0)
        self.assertEqual(derived["coverage"]["2"]["both"], 225)
        for row in self.data["scores"].values():
            self.assertEqual(row["budget"], row["ceiling"])
            self.assertEqual(row["answer"], row["copy"])
        for name, responses in (("official", (2,)*5), ("local", (1,)*5), ("budget", LIMITS), ("answer", WANTED)):
            for i, key in enumerate(ORDER):
                case = self.data["scores"][key][name]
                self.assertEqual(case["hit"], 32*int(WANTED[i] == responses[i]))
        counts = self.data["primary"]
        for method, row in counts.items():
            self.assertEqual(row["entered"]-counts["copy"]["entered"],
                             3*(row["applied"]-counts["copy"]["applied"])+160*int(method in ("budget","ceiling")))

    def test_actual_quantity_and_official_target(self):
        totals = self.data["primary"]
        for name in totals:
            row = totals[name]
            self.assertEqual(row["hit"], row["completed"])
            self.assertEqual(row["excellent"], row["completed"])
            self.assertEqual(row["missed_amount"]+row["official"], 160)
        self.assertEqual(totals["official"]["official"], totals["copy"]["official"])
        self.assertEqual(totals["copy"]["completed"]-totals["official"]["completed"], 96)
        self.assertEqual(totals["local"]["official"], 0)
        for baseline, complete, units, extra_calls in (("official", 3, 3, 9), ("local", 2, 4, 6),
                                                       ("budget", 3, 4, 4)):
            for key, amount in (("completed", complete), ("units", units), ("entered", extra_calls)):
                self.assertEqual(totals["copy"][key]-totals[baseline][key], 32*amount)
        self.assertEqual(sum(r["entered"] for r in self.data["sdk"].values()), 19728)
        self.assertEqual(sum(r.get("refusals", 0) for r in self.data["sdk"].values()), 160)
