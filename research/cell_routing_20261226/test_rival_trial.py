from fractions import Fraction
from statistics import median
import unittest

from massive_data import ROOT,checked
from rival_trial import evaluate,freeze

INPUT="2583b6442189232efc04283ed542334d18245d62a4433da2722229e358d58060"
FREEZE="eb040e0815489c2517600408c6ef7eade199630da393f61106df47b22e118a7a"
OUTPUT="a687a0c86b72e2b564739aae979b3d1646b41367cd1e4f55056abe13245a1b0b"
BENCH="ec5e8d607c1faa62cbe3a7af5c84a9e07d54f8bb8c312cfc7fb450e1a39702f2"


class Reserve(unittest.TestCase):
    def test_fixed_inputs_and_results(self):
        self.assertEqual(freeze()[0],checked(ROOT/"rival_frozen.json",FREEZE))
        result=evaluate(INPUT,FREEZE)
        self.assertEqual(result,checked(ROOT/"rival_study.json",OUTPUT))
        self.assertFalse(result["quality"])
        self.assertFalse(result["support"])
        for key,d,n in (("four",0,896),("six",15,1344),("reserve",36,3000)):
            p=result["results"][key]
            e=p["effects"]["bp"]
            self.assertEqual(p["requests"],n)
            self.assertEqual(e["gain"],d)
            self.assertEqual(e["rescued"]-e["lost"],d)
            self.assertGreater(Fraction(e["tail"]),Fraction(1,60))
        self.assertEqual(result["results"]["six"]["effects"]["previous"]["gain"],-1)

    def test_paired_clock(self):
        times=checked(ROOT/"rival_bench.json",BENCH)
        for row in times.values():
            for k,v in row["ns"].items():
                self.assertEqual(len(v),31)
                self.assertTrue(all(0<fit<total and 0<score and fit+score==total for fit,score,total in v))
                self.assertEqual(row["median"][k],list(map(median,zip(*v))))
            for j in (0,2):
                self.assertLess(row["median"]["rival"][j],row["median"]["bp"][j])


if __name__=="__main__":
    unittest.main()
