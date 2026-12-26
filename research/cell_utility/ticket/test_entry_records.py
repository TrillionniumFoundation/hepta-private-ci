import json
from unittest import TestCase
from .entry import HERE,SEEDS,PLANS,gate


class Results(TestCase):
    def test_temporal(self):
        d = json.loads((HERE/"entry_score.json").read_bytes())
        lock = json.loads((HERE/"entry_lock.json").read_bytes())
        self.assertEqual([sum(a) for a in lock["counts"]["observations"]],[64122,7228])
        self.assertEqual(lock["counts"]["exits"],6)
        self.assertEqual(set(d),set(lock["rules"]))
        for seed in SEEDS:
            trace = d[str(seed)]
            arms = trace["scores"]
            self.assertEqual(gate(arms),trace["checks"])
            self.assertFalse(any((trace["passed"],all(trace["checks"].values()))))
            for k in PLANS:
                r = arms[k]
                p,q = r["feedback"],r["observed"]
                self.assertEqual(p["all"]["steps"],46987)
                self.assertEqual(p["requested"],[278,839,121])
                for kind in ("all","legacy","novel"):
                    self.assertEqual(p[kind]["complete"],q[kind]["complete"])
                self.assertEqual(p["all"]["complete"],p["legacy"]["complete"]+p["novel"]["complete"])
                if "capacity" in r:
                    c = r["capacity"]
                    self.assertEqual(c["protected"],arms["closed"]["feedback"]["all"]["complete"])
                    self.assertEqual(sum(c["reasons"].values()),586)
                    self.assertLessEqual(c["maximum_mixed"],c["reasons"].get("eligible",0))
                    if c["protected"]-p["legacy"]["complete"]<=41:
                        self.assertLessEqual(p["all"]["complete"],c["total"])
                        self.assertLessEqual(p["novel"]["complete"],c["maximum_mixed"])
            x = arms["main"]["feedback"]
            self.assertEqual(x["novel"]["complete"],109)
            self.assertEqual(x["correct"],[63,384,32])
            self.assertGreater(x["all"]["false_calls"],arms["bp6"]["feedback"]["all"]["false_calls"])
            for k in ("bp6","bp8"):
                self.assertGreater(x["all"]["complete"],arms[k]["feedback"]["all"]["complete"])
                self.assertLess(x["all"]["correct"],arms[k]["feedback"]["all"]["correct"])
