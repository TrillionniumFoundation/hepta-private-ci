import unittest
from .report import read,HERE,json,F,root
from .simplex import dot
from .receiver import PRICE,sufficient


class Check(unittest.TestCase):
    def test_primal(self):
        old = json.loads((HERE/"../direct_poll_joint/results.json").read_bytes())
        v = read()
        self.assertEqual(v["prior"],root(old))
        self.assertEqual(set(v["panels"]),set(old["panels"]))
        for name,panel in v["panels"].items():
            self.assertGreaterEqual(F(panel["local"]),F(panel["fixed"]))
            self.assertGreaterEqual(F(panel["fixed"]),0)
            self.assertEqual(panel["walks"]["paths"],5)
            for d,arms in panel["delays"].items():
                for label,result in arms.items():
                    b = F(result["bound"])
                    law = list(map(F,result["law"]))
                    self.assertEqual(sum(law),1)
                    self.assertEqual(law[0],b)
                    self.assertGreaterEqual(min(law),0)
                    self.assertEqual(F(result["history"][-1][0]),b)
                    self.assertLessEqual(F(result["history"][-1][1]),0)
                    self.assertEqual(F(result["shared"]),F(old["panels"][name][d]["shared"]["fees"][label]["best"]))
                    self.assertEqual(F(result["independent"]),-PRICE*int(label[-1]))
                    self.assertEqual(F(result["shared_fixed"])-F(result["shared"]),
                                     F(panel["local"])-F(panel["fixed"]))

    def test_dual(self):
        for panel in read()["panels"].values():
            for arms in panel["delays"].values():
                for result in arms.values():
                    if "proof" not in result:
                        self.assertEqual(F(result["bound"]),1)
                        continue
                    proof = result["proof"]
                    a = [tuple(map(F,item["net"])) for item in proof]
                    u = [F(item["multiplier"]) for item in proof]
                    values = list(map(F,result["policy"]))
                    threshold = F(result["bound"])
                    for j,vec in enumerate(zip(*a,strict=True)):
                        self.assertGreaterEqual(dot(u,vec),int(j==0)-threshold)
                        self.assertEqual(dot(u,vec),values[j]*sum(u))
                    self.assertEqual(dot(values,map(F,result["law"])),0)
                    for item in proof:
                        self.assertEqual(item["walks"]["paths"],5*panel["classes"])
                    for sample in result["probes"].values():
                        margin = F(sample["local"])
                        self.assertGreater(margin,0)
                        self.assertEqual(sample["takes_preloaded"],sufficient(margin,result["bundle"]["size"]))
                        self.assertEqual(sample["takes_both"],sufficient(margin,result["bundle"]["size"]-
                                                                         panel["control"]["size"]))
