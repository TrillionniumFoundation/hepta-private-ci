from unittest import TestCase
import json
from .run import HERE,lock
from .envelope import PRICES


class Test(TestCase):
    def test_policy(self):
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_online/results.json").read_bytes())
        self.assertEqual(data["training"],old["training"])
        self.assertEqual(data["audit"],{k:old["evaluation"]["audit"][k] for k in ("details","status")})
        for name,d in data["results"].items():
            orientation,center,panel = name.split("/")
            self.assertLessEqual(d["low"],d["high"])
            previous = None
            for p in PRICES:
                row = d["totals"][str(p)]
                self.assertLessEqual(row["single"],row["upper"])
                self.assertLessEqual(max(row["quarter"],row["all"],row["never"]),row["upper"])
                self.assertLessEqual(row["upper"],row["free_ceiling"])
                self.assertLessEqual(row["upper"],row["relaxed"])
                self.assertEqual(row["never"],0)
                if previous is not None:
                    self.assertLessEqual(row["upper"],previous)
                previous = row["upper"]
                if panel not in ("all","unseen"):
                    continue
                for rate in ("all","quarter","never"):
                    other = old["evaluation"]["panels"][orientation+"/"+rate+"/"+panel]
                    self.assertEqual(d["reads"][rate],other["status"])
                    trial = other["metrics"]["ridge_"+center]
                    cold = other["metrics"]["local" if center=="zero" else "mid"]
                    gain = (cold["loss"]-trial["loss"])*d["tasks"]-round(p*d["reads"][rate]*10**12)
                    self.assertLessEqual(abs(gain-row[rate]),d["tasks"]+1)
