from fractions import Fraction as F
import unittest
from .report import read
from .run import lock,root,HERE,json


class Test(unittest.TestCase):
    def test_chain(self):
        r = read()
        self.assertEqual(r["source"],lock())
        self.assertEqual(r["prior"],root(json.loads(
            (HERE/"../direct_poll_stop/results.json").read_bytes())))

    def test_training_controls(self):
        old = json.loads((HERE/"../direct_poll_stop/results.json").read_bytes())
        for name,panel in read()["panels"].items():
            budget,measure = name.split("/")
            for price,row in panel["prices"].items():
                for mode in ("fixed","signed","arrived"):
                    known = old["reports"][f"pooled/{budget}/{price}/{mode}"]
                    if measure=="grid":
                        low = min(known["zero"]["grid"])
                        mean = F(known["zero"]["sum_grid"],5)
                    else:
                        low = known["zero"]["min"]
                        if known["k"]==0:
                            mean = F(0)
                        else:
                            self.assertEqual(mode,"fixed")
                            mean = F(row["training"])
                    for cap,v in row["records"].items():
                        if cap=="None" or low>=-int(cap):
                            self.assertLessEqual(mean,F(v["mean"]))

    def test_caps(self):
        for name,p in read()["panels"].items():
            previous = None
            for price in ("0","1","5"):
                v = p["prices"][price]
                m = F(v["records"]["None"]["mean"])
                self.assertLessEqual(F(v["training"]),F(v["best_fixed"]))
                self.assertLessEqual(F(v["best_fixed"]),m)
                self.assertLessEqual(m,F(v["omniscient"]))
                if previous is not None:
                    self.assertLessEqual(m,previous)
                previous = m
                for cap,row in v["records"].items():
                    self.assertLessEqual(row["win"]+row["loss"],p["measure"])
                    self.assertLessEqual(row["least"],F(row["mean"]))
                    self.assertLessEqual(F(row["mean"]),row["best"])
                    if cap!="None":
                        self.assertGreaterEqual(row["least"],-int(cap))
                    if name.startswith("guard"):
                        self.assertLessEqual(row["biggest_wire"],220)
                        self.assertLessEqual(row["biggest_rounds"],96)


if __name__=="__main__":
    unittest.main()
