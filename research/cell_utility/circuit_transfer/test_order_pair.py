import json
import os
from pathlib import Path
import unittest

import order_pair as p
import order_optional as e

ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def data(name):
    return json.loads(Path(__file__).with_name("order_"+name+".json").read_bytes())


class PairTest(unittest.TestCase):
    def test_counters(self):
        m = p.bank([(0,0,1,1,2)])
        self.assertEqual(m[((3,0,1),0)],2)
        self.assertEqual(m[((3,1,2),1)],2)
        self.assertEqual(m[((0,-1,0,1,2,2),0)],1)
        self.assertEqual(m[((1,0,0,1,1,2),0)],1)
        self.assertEqual(m[0,0],1)

    def test_bound(self):
        v = data("pair")
        self.assertEqual(v["summary"],p.summary(v["folds"]))
        c = v["summary"]["combined"]
        self.assertEqual(c["results"]["0/2"],[756,354,727,2925,5201,15398,382])
        self.assertEqual(c["results"]["selected"][1],350)
        self.assertEqual(c["ceiling"],384)
        upper = data("linear")
        for name,d in v["folds"].items():
            self.assertLessEqual(d["ceiling"],upper[name]["conditional"])
            self.assertEqual(d["results"]["selected"],d["results"][d["chosen"]])
            self.assertLessEqual(max(r[1] for r in d["results"].values()),d["ceiling"])

    @unittest.skipUnless(all(ARGS),"simulated agent inputs")
    def test_raw(self):
        self.assertEqual(p.report(*map(Path,ARGS)),data("pair"))
        self.assertEqual(e.report(*map(Path,ARGS)),data("optional"))


if __name__=="__main__":
    unittest.main()
