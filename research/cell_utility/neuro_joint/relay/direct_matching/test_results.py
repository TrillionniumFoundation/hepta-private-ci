from hashlib import sha256
from unittest import TestCase
from .report import HERE,read


class Results(TestCase):
    def test_lock(self):
        result = read("results.json")
        self.assertEqual(read("source.json"),result["source"])
        for k,v in result["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(result["robust"],all(p["mix"]["free"]["maximum"]["low_units"]>0
                                             for p in result["panels"].values()))

    def test_bounds(self):
        result = read("results.json")
        for p in result["panels"].values():
            for methods in p.values():
                n = methods["free"]["tasks"]
                self.assertLessEqual(methods["text"]["all_four"],methods["bits"]["all_four"])
                for name,r in methods.items():
                    self.assertEqual(r["switches"],r["affected"]+r["feasible_switches"])
                    self.assertEqual(r["switch_tasks"],r["impossible"]+r["feasible_switch_tasks"])
                    self.assertLessEqual(r["fixed"]["matched"],r["maximum"]["matched"])
                    for stage in ("fixed","maximum"):
                        c = r[stage]
                        self.assertEqual(c["unknown"]+c["matched"],r["switches"])
                        self.assertGreaterEqual(c["high_units"]-c["low_units"],10*c["unknown"])
                    c = r["conditional"]
                    if not c:
                        self.assertEqual(r["feasible_switches"],0)
                        continue
                    self.assertEqual(c["tasks"],n-r["impossible"])
                    self.assertEqual(c["positive"]+c["negative"]+c["zero"],c["assignments"])
                    self.assertLessEqual(c["low"],c["mean"])
                    self.assertLessEqual(c["mean"],c["high"])
                    if name=="free":
                        self.assertEqual(c["assignments"],24**n)
                        self.assertAlmostEqual(r["observed"],r["fixed"]["low"])
                        self.assertAlmostEqual(c["high"],r["maximum"]["high"])
                        self.assertAlmostEqual(c["low"],r["maximum"]["low"])

    def test_total_gain(self):
        panels = [p["mix"] for p in read("results.json")["panels"].values()]
        self.assertEqual(sum(p["text"]["maximum"]["unknown"] for p in panels),145)
        self.assertEqual(sum(p["free"]["maximum"]["high_units"] for p in panels),-215)
        self.assertEqual(sum(p["free"]["maximum"]["low_units"] for p in panels),-255)
