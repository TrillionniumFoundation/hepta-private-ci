import json
import os
from pathlib import Path
import unittest

import order_sparse as m
from order_repeat import fit

HERE = Path(__file__).parent
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def data(name):
    return json.loads((HERE/("order_"+name+".json")).read_bytes())


class Sparse(unittest.TestCase):
    def test_baselines(self):
        report = data("sparse")
        self.assertFalse(report["qualified"])
        self.assertEqual(m.summarize(report["folds"]),report["summary"])
        joint = report["summary"]["combined"]
        self.assertEqual(joint["upper"],[351,356,655])
        self.assertEqual(joint["traffic"]["global"],[173,25])
        previous = {**data("repeat")["folds"],**data("telecom")["folds"]}
        for key,d in report["folds"].items():
            for name,method in (("transition","default"),("conditional","backoff"),("pair","pair")):
                self.assertEqual(previous[key]["model"][name]["all"],d["measures"][method])
            self.assertEqual(data("linear")[key]["conditional"],d["upper"][2])
            self.assertEqual(len(d["withdraw"]),3)
            x = d["measures"]["default"]
            self.assertTrue(x[1]<=d["upper"][0]<=d["upper"][1]<=d["upper"][2]<=x[0])

    def test_voting(self):
        bank = [(0,1),(0,2),(0,2),(1,0)]
        c = fit(bank,("conditional","pair"))
        self.assertEqual(m.misses([(1,0)],c)[1],[0,1,1])
        bank[-1:] = [(1,0),(1,0)]
        c = fit(bank,("conditional","pair"))
        self.assertEqual(m.misses([(1,0)],c)[1],[1,1,1])
        before = m.policy(c,[(0,1)])
        after = m.policy(c,[(1,0)])
        self.assertFalse(before[0]["global"])
        self.assertEqual(m.roll((0,1),c,after[0]["global"]),(1,0))

    @unittest.skipUnless(all(ARGS),"public archives")
    def test_replay(self):
        self.assertEqual(m.report(*map(Path,ARGS)),data("sparse"))


if __name__=="__main__":
    unittest.main()
