import unittest
import json
from fractions import Fraction as F
from .run import HERE,root,lock
from .report import read


class Check(unittest.TestCase):
    def test_links(self):
        v = read()
        self.assertEqual(v["source"],lock())
        self.assertEqual(v["prior"],root(json.loads(
            (HERE/"../direct_poll_edge/results.json").read_bytes())))

    def test_bounds(self):
        for key,series in read()["panels"].items():
            count = 36 if key.startswith("0") else 32
            for d,t in series.items():
                for name,items in t["slots"].items():
                    self.assertEqual(len(items["by_release"]),count)
                    self.assertEqual(items["cardinality"][0],1)
                    for m in items["menu"]:
                        if t["ceiling"] is not None:
                            self.assertLessEqual(F(m["ceiling"]),F(t["ceiling"]))
                        for path,price in m["fee"].items():
                            vals = tuple(map(F,price["values"]))
                            if path.endswith("7"):
                                for x,y,p in zip(vals,m["fee"][path[:-1]+"1"]["values"],read()["prices"],strict=True):
                                    self.assertEqual(F(y)-x,6*F(p))


if __name__=="__main__":
    unittest.main()
