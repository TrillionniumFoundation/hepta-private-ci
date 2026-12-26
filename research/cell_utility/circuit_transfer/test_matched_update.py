from collections import Counter
import json
import os
from pathlib import Path
import unittest
import numpy as np

import matched_update as m


class Paired(unittest.TestCase):
    def setUp(self):
        self.rec = json.loads(Path(__file__).with_name("matched_time.json").read_bytes())

    def test_order(self):
        self.assertEqual(list(m.OPERATORS),self.rec["operators"])
        for i in range(4):
            self.assertEqual(sorted(o[i] for o in m.ORDERS),list(range(4)))
        pairs = Counter((a,b) for seq in m.ORDERS for a,b in zip(seq,seq[1:]))
        self.assertEqual(len(pairs),12)
        self.assertEqual(set(pairs.values()),{1})

    def test_counts(self):
        for item in self.rec["streams"]:
            self.assertTrue(item["aligned"])
            for results in item["methods"].values():
                n = results["result"]
                self.assertEqual(n["steps"],128)
                self.assertEqual(n["accepted"],128)
                self.assertEqual(n["fallback"]+n["decision_diff"]+n["coefficient_diff"],0)
                self.assertEqual(sorted(d["rank"] for d in results["clock"]),list(range(4)))
                for d in results["clock"]:
                    self.assertEqual(d["selection"]+d["kernel"]+d["validation"]+d["other"],d["cpu"])

    def test_activation(self):
        g = np.random.default_rng(627)
        x = g.integers(0,2,(15,9)).astype(float)
        x[:7,3:] = 0
        y = np.eye(2)[np.arange(15)%2]
        p = np.eye(9)/4
        w = np.zeros((9,2))
        for sl in (slice(0,7),slice(7,15)):
            which = np.arange(3 if sl.start==0 else 9)
            pp,ww = m.r.recursive(p[np.ix_(which,which)],w[which],x[sl][:,which],y[sl])
            p[np.ix_(which,which)],w[which] = pp,ww
            now = x[:sl.stop]
            exact = np.linalg.solve(now.T@now+4*np.eye(9),now.T@y[:sl.stop])
            np.testing.assert_allclose(w,exact,atol=1e-12)

    @unittest.skipUnless(os.getenv("TELE") and os.getenv("MODES72"),"requires public archives")
    def test_recompute(self):
        repeated = m.run(Path(os.environ["TELE"]),Path(os.environ["MODES72"]))
        for l,r in zip(repeated["streams"],self.rec["streams"],strict=True):
            self.assertTrue(l["aligned"])
            for k in m.OPERATORS:
                self.assertEqual(l["methods"][k]["result"],r["methods"][k]["result"])


if __name__=="__main__":
    unittest.main()
