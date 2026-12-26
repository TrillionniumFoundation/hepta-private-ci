from unittest import TestCase
from .report import read
from .run import lock,digest
from .study import CASES


class Charges(TestCase):
    def test_costs(self):
        data = read()
        prior = read("../direct_flight_meter/results")
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["previous"],digest(prior))
        for name in ("original","exchanged"):
            for now,old in zip(data[name]["observed"]["panels"],prior[name]["observed"]["panels"],strict=True):
                self.assertEqual(now["prior"],old["prior"])
                for width,rule,mode in CASES:
                    anchor = f"{rule}_{width}"
                    case = now["profiles"][anchor+"_"+mode]
                    x = case["counts"]
                    n = case["trace"][0]
                    self.assertEqual(x[10]+x[8],336)
                    self.assertLessEqual(x[8],x[7])
                    self.assertEqual(case["up"]+case["down"]+x[9],x[8])
                    self.assertLessEqual(case["background"],511)
                    self.assertEqual(case["net"],1000*n-case["up"]-case["down"]-case["fee"]-sum(case["wire"]))
                    if mode == "previous":
                        self.assertEqual(dict(case,counts=x[:14]),old["profiles"][anchor])
                    if mode in ("previous","post"):
                        self.assertEqual(x[14],0)
                    self.assertTrue(mode=="pre" or x[15]==0)
