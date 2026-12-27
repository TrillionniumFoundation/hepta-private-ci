import unittest
from .report import F,read,root,json,HERE
from .run import PRICE,RISKS


class Check(unittest.TestCase):
    def test_link(self):
        v = read()
        self.assertEqual(v["prior"],root(json.loads((HERE/"../direct_poll_cover/results.json").read_bytes())))
        for label in ("log","bill"):
            t = v[label]
            self.assertEqual(len(t["lookup"]),32)
            for j,k in enumerate(t["lookup"]):
                self.assertIsNotNone(k)
                row = t["options"][k]
                self.assertEqual(j&row["detected"],j)
                self.assertEqual(row["minimum"],min(row["power"]))
                self.assertEqual(F(row["cost"]),PRICE*(F(row["bytes"])+F(row["rounds"])))
                self.assertEqual(F(row["worst"]),min(map(F,row["gain"])))

    def test_levels(self):
        v = read()
        for label in ("log","bill"):
            t = v[label]
            for level,k in enumerate(t["best"]):
                row = t["options"][k]
                self.assertGreaterEqual(row["minimum"],level)
                self.assertEqual(F(row["gain"][0]),
                    max(F(x["gain"][0]) for x in t["options"] if x["minimum"]>=level))
                for item,risk in zip(row["approval"],RISKS,strict=True):
                    if row["minimum"]==0:
                        self.assertIsNone(item)
                    else:
                        B = 1-F(7,151)*F(row["minimum"],5)
                        n = item["n"]
                        self.assertLessEqual(B**n,risk)
                        self.assertGreater(B**(n-1),risk)
                        self.assertEqual(F(item["net"]),n*F(row["gain"][0]))
                        self.assertEqual(F(item["spent"]),n*F(row["cost"]))
