from fractions import Fraction as F
from hashlib import sha256
from unittest import TestCase

from prefix import root
from .report import HERE,read


class GainResults(TestCase):
    def setUp(self):
        self.r = read("results.json")

    def test_locks(self):
        models = read("training.json")
        self.assertEqual(self.r["training"],root(models))
        self.assertEqual(models["source"],read("source.json"))
        for k,v in models["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        for record in models["models"].values():
            for key,m in record["models"].items():
                self.assertEqual(record["costs"][key]["labels"],128 if key.endswith("16") else 64)
                self.assertEqual([F(v,m["difference"][1]) for v in m["difference"][0]],
                                 [F(a,m["z"][1])-F(b,m["y"][1])
                                  for a,b in zip(m["z"][0],m["y"][0],strict=True)])

    def test_scores(self):
        flags = []
        for panel in self.r["panels"].values():
            n = panel["trials"]
            self.assertEqual(n,panel["tasks"]*4)
            for price,cases in panel["outcomes"].items():
                for order,values in cases.items():
                    for name,v in values.items():
                        self.assertAlmostEqual(v["net"],v["gross"]-v["count"]*int(price)/(100*n))
                        self.assertAlmostEqual(v["net_gain"],v["net"]-panel["base"])
                        self.assertEqual(v["count"]+n,v["launches"])
                        self.assertEqual(v["count"],cases["same"][name]["count"])
                        self.assertEqual(v["net_assistant_turns"],v["second_turns"]-v["avoided_original_turns"])
            main = panel["outcomes"]["10"]
            for name,contrast in panel["compared"].items():
                self.assertAlmostEqual(contrast["delta"],main["same"]["mix"]["net"]-main["same"][name]["net"])
                flags.append(contrast["interval"][0]>0)
            for order,strata in panel["prompts"].items():
                self.assertEqual(sum(v["trials"] for v in strata.values()),n)
                self.assertEqual(sum(v["switches"] for v in strata.values()),main[order]["mix"]["count"])
                self.assertAlmostEqual(sum(v["contribution"] for v in strata.values()),main[order]["mix"]["net_gain"])
        self.assertEqual(len(flags),18)
        self.assertEqual(all(flags),self.r["success"])
