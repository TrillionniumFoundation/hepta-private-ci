"""Reproduce aggregate comparisons without the SDK or any task data."""
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class Published(unittest.TestCase):
    def setUp(self):
        self.train = json.loads((HERE/"lock.json").read_text())
        self.panels = json.loads((HERE/"results.json").read_text())

    def rows(self):
        yield self.train["sample"], 27, self.train["prices"]
        for k, expected in (("held", 9), ("extra", 218), ("seen", 64)):
            row = self.panels[k]
            yield row["readings"], expected, row["prices"]

    def test_endpoints(self):
        self.assertEqual(self.train["table"], dict(global_choice="N", learn=["B", "N"]))
        for s, n, prices in self.rows():
            rows = s["totals"]
            for k, row in rows.items():
                for field in ("tasks", "passed", "excellent", "same", "same_actions", "same_state",
                              "line", "report", "identity", "location"):
                    self.assertEqual(row[field], n)
                for field in ("extra", "missed", "drift"):
                    self.assertEqual(row[field], 0)
                for field in ("account", "device", "quote", "assertions"):
                    self.assertEqual(row[field], rows["D"][field])
                self.assertEqual(row["entered"], 4*n+sum(row[f] for f in ("account", "device", "quote", "reads")))
                for base, p in s["paired"][k].items():
                    self.assertEqual(p["more"]+p["equal"]+p["fewer"], n)
                    self.assertEqual(p["extra"], row["reads"]-rows[base]["reads"])
            self.assertEqual(rows["H"], rows["learn"])
            self.assertEqual(rows["global"], rows["N"])

    def test_query_counts(self):
        for s, n, prices in self.rows():
            rows = s["totals"]
            site = s["location"]
            a = rows["N"]["attached"]
            self.assertEqual(site["home"]["tasks"]+site["away"]["tasks"], n)
            self.assertEqual(rows["N"]["bars"]+a, n)
            self.assertEqual(rows["N"]["reads"], 2*n-a)
            self.assertEqual(rows["D"]["reads"], 4*n)
            self.assertEqual(rows["P"]["reads"], 2*n)
            self.assertEqual(rows["M"]["reads"], 3*n-a)
            self.assertEqual(rows["B"]["reads"], n+site["away"]["tasks"])
            self.assertEqual(rows["H"]["reads"], site["away"]["N"]+site["home"]["tasks"])
            self.assertEqual(rows["H"]["reads"], s["oracle"])
            self.assertEqual(rows["limited"]["attached"]+rows["limited"]["bars"], 0)
            for name, entry in prices.items():
                w, r = map(int, name.split(","))
                fees = entry["fees"]
                self.assertEqual(entry["table"], self.train["prices"][name]["table"])
                self.assertEqual(fees["P"]-fees["N"], (w-r)*a)
                for k, row in rows.items():
                    if k not in ("learn", "global"):
                        self.assertEqual(fees[k], row["reads"]+(w-1)*row["bars"]+r*row["attached"])
                    if k != "limited":
                        self.assertLessEqual(fees["oracle"], fees[k])
                self.assertEqual(fees["global"], fees[entry["table"]["global_choice"]])

    def test_sdk(self):
        self.assertFalse(self.panels["extra"]["sdk"])
        for key in ("held", "seen"):
            item = self.panels[key]
            self.assertEqual(len(item["sdk"]), 9)
            for arm, row in item["sdk"].items():
                self.assertEqual(row["entered"], item["readings"]["totals"][arm]["entered"])
                self.assertEqual(row["interruptions"], row["approved"])
                self.assertEqual(row["approved"], row["entered"])
                self.assertEqual(row["model_calls"], row["tasks"]+row["entered"])
                self.assertEqual(row["permissions"], row["tasks"])

    def test_finite_support(self):
        from .support import summary
        held = summary()
        self.assertEqual(json.loads((HERE/"support.json").read_text()), held)
        self.assertEqual(held["teacher_calls"], 1305)
        for key, counts in held["witnesses"].items():
            readings = self.panels[key]["readings"]["totals"]
            self.assertEqual(counts["fixed_N_regret"], readings["N"]["reads"]-readings["H"]["reads"])
            self.assertEqual(counts["fixed_B_regret"], readings["B"]["reads"]-readings["H"]["reads"])
