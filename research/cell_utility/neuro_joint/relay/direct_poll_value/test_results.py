from fractions import Fraction as F
import json
import unittest
from .run import HERE,root,lock
from .report import read


class Test(unittest.TestCase):
    def test_links(self):
        out = read()
        self.assertEqual(out["source"],lock())
        self.assertEqual(out["prior"],root(json.loads((HERE/"../direct_poll_curve/decisions.json").read_bytes())))

    def test_price(self):
        for label,group in read()["panels"].items():
            for key,v in group["configs"].items():
                for name,r in v["probes"].items():
                    self.assertEqual(sum(r["lengths"]),3600000000)
                    if name in ("joint","byte_full","round_full"):
                        self.assertLessEqual(F(r["greatest"]),0)
                if "/1760/" in key:
                    free = group["configs"][key.replace("/1760/","/0/")]
                    self.assertLessEqual(F(v["x"]),F(free["x"]))
                    self.assertEqual(v["y"],free["y"])


if __name__=="__main__":
    unittest.main()
