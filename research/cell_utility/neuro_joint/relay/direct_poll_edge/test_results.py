import unittest
from fractions import Fraction as F
from .report import read
from .run import HERE,root,json,lock
from .bridge import MASKS
from .series import slopes,optimum


class Verdict(unittest.TestCase):
    def test_links(self):
        report = read()
        self.assertEqual(report["source"],lock())
        self.assertEqual(report["prior"],root(json.loads(
            (HERE/"../direct_poll_unit/results.json").read_bytes())))
        self.assertEqual([r["count"] for r in report["split"]],[9,8])

    def test_side(self):
        for k,panel in read()["panels"].items():
            n = 36 if k.startswith("0") else 32
            self.assertEqual(panel["bytes"],2*n+4)
            self.assertEqual(panel["rounds"],2)
            self.assertEqual(panel["measure"],5 if k.endswith("grid") else 3600000000)
            s = panel["source"]
            prev = None
            for delay in ("0","1","10","60"):
                d = panel["arms"][delay]
                self.assertEqual(panel["local"],d["heartbeat"]["hull"])
                self.assertFalse(d["heartbeat"]["existing"]["positive"])
                for label in MASKS:
                    row = d[label]
                    for price,r in row["probes"].items():
                        p = F(price)
                        a,b,c = map(F,r)
                        self.assertEqual(b,a-p*(2*n+6))
                        self.assertEqual(c,b+F(s["gain"])-p*(F(s["wire"])+F(s["rounds"])))
                    if prev is not None:
                        faster = prev[label]["hull"]
                        slower = row["hull"]
                        for p in [0,*slopes(faster),*slopes(slower)]:
                            self.assertGreaterEqual(optimum(faster,p),optimum(slower,p))
                prev = d


if __name__=="__main__":
    unittest.main()
