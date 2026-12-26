from unittest import TestCase
from .evaluate import HERE,source,read,CONTROLS


class Result(TestCase):
    def test_new(self):
        r = read(HERE,"results.json")
        self.assertEqual(r["source"],source())
        self.assertEqual(r["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(r["overlap"],dict(common=0,previous=656,last_14240=0,unique=4096))
        self.assertFalse(r["passed"])
        self.assertEqual(r["payments"]+r["adoptions"],0)
        for name,law in r["law"].items():
            self.assertEqual(set(law["comparisons"]),set(CONTROLS))
            for k,cmp in law["comparisons"].items():
                self.assertEqual(cmp["passed"],all(cmp["checks"].values()) and cmp["paired"][0]>0)
                self.assertEqual(cmp["passed"],name=="learned" or k in ("cube","individual","permuted"))
            for k,v in r["tally"].items():
                self.assertEqual(v["changed"],law["changes"][k]["changed"])
        q = r["law"]["independent"]
        for name in ("label","sphere"):
            self.assertLess(q["comparisons"][name]["paired"][1],0)
        self.assertEqual(q["changes"]["marginal"],dict(changed=377,J_down=136,mean_down=174,calls_up=2))
        self.assertLess(q["values"]["marginal"]["mean"][1],q["values"]["base"]["mean"][0])
        self.assertGreater(q["values"]["marginal"]["J"][0],q["values"]["base"]["J"][1])
